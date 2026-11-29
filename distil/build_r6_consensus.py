"""Build DS2-R6-Consensus by surgically purifying Teacher-downgraded critical labels
in `distil/ds2_r5_balanced/train.jsonl` via deterministic clinical cues + `gemini-4-hydrogen`
double consensus.

STRICT INTEGRITY:
- Reads ONLY `distil/ds2_r5_balanced/train.jsonl` (NEVER touches Set A, Stage-33, or Suite D).
- Patches ONLY the specific flagged field when BOTH the clinical pattern AND `gemini-4-hydrogen`
  independently agree, preserving all other Teacher fields and all R5 negation rows untouched.
"""

from __future__ import annotations

import concurrent.futures
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

from google import genai
from google.genai import types

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.schema_utils import allowed_urgencies, canonicalize_label, serialize_canonical_json, validate_clinical_and_urgency

TRAIN_IN = REPO_ROOT / "distil" / "ds2_r5_balanced" / "train.jsonl"
TEST_IN = REPO_ROOT / "distil" / "ds2_r5_balanced" / "test.jsonl"
JOB_DESC_PATH = REPO_ROOT / "distil" / "ds2" / "job_description.json"
CONFIG_IN = REPO_ROOT / "distil" / "ds2" / "config.yaml"
SCHEMA_PATH = REPO_ROOT / "codec" / "extraction.schema.json"
OUT_DIR = REPO_ROOT / "distil" / "ds2_r6_consensus"
AUDIT_LOG = REPO_ROOT / "distil" / "r6_consensus_audit.jsonl"

MODEL_ID = "gemini-4-hydrogen"

PATTERNS = {
    "collapse": re.compile(
        r"(collaps|fell down|eingestürzt|stürzt|schutt|rubble|обруш|обвалил|завал|çöktü|yıkıl|انهار|انهيار|ركام)",
        re.I,
    ),
    "co_symp": re.compile(
        r"(dizzy|dizz|nausea|headache|schwindl|übel|kopfweh|kopfschmerz|кружл|нудит|тошн|голова|головн|ватн|baş.*dön|mide.*bulan|دوار|غثيان|صداع|faint|baygın|unconscious|задих|breathing)",
        re.I,
    ),
    "trapped": re.compile(
        r"(trapped|cant get out|can't get out|stuck|jammed|klemmt|komme.*nicht raus|komm.*nicht raus|komme.*nicht hoch|nicht.*runter|не можемо вийт|не можу вийт|не можемо вниз|застряг|mahsur|sıkıştı|açılmıyor|عالق|محاصر|لا أستطيع الخروج|لا يستطيع)",
        re.I,
    ),
    "hypo": re.compile(
        r"(hypoglyc|low blood sugar|sugar drop|unterzucker|цукор.*впав|гіпоглік|şeker.*düştü|هبوط السكر|انخفاض السكر|сахар.*упал)",
        re.I,
    ),
    "no_sugar": re.compile(
        r"(no juice|no sugar|nothing sweet|nothing to give|kein.*zucker|kein.*saft|nichts süß|нема.*цукр|нема.*соку|нічого солодк|şeker yok|meyve suyu yok|tatlı.*yok|لا يوجد سكر|لا عصير|ما في سكر)",
        re.I,
    ),
    "anaph": re.compile(
        r"(epipen|allergy|allergic|swollen|hives|anaphyla|алергі|набряк|отек|alerji|şişti|حساسية|تورم)",
        re.I,
    ),
    "no_med": re.compile(
        r"(don't have|dnt have|dont have|no medicine|no epipen|left it|ran out|empty|at my sister|kein.*medik|nicht dabei|немає ліків|закінчил|ilacı yok|ilaç yok|لا يوجد دواء|نفد)",
        re.I,
    ),
    "unresponsive": re.compile(
        r"(not answering|not responding|unresponsive|passed out|won't wake|wont wake|nicht ansprechbar|nicht mehr wach|bewusstlos|не відповідає|не реагує|втратив свідом|втратила свідом|cevap vermiyor|bayıldı|baygın|لا يستجيب|لا يرد|فاقد الوعي|أغمي)",
        re.I,
    ),
}


def find_candidate_flags(msg: str, lbl: Dict[str, Any]) -> Set[str]:
    med = lbl.get("medical") or {}
    haz = lbl.get("hazards") or {}
    nds = lbl.get("needs") or {}
    flags: Set[str] = set()

    # 6 under-recalled critical slots (upgrade to "critical" only if Gemini ALSO predicts "critical")
    if haz.get("structural") != "critical" and PATTERNS["collapse"].search(msg):
        flags.add("up:hazards.structural")
    if haz.get("smoke_co") == "yes" and PATTERNS["co_symp"].search(msg):
        flags.add("up:hazards.smoke_co")
    if (
        any(haz.get(h) in ("yes", "critical") for h in ("gas", "fire", "structural", "smoke_co", "water"))
        and PATTERNS["trapped"].search(msg)
        and nds.get("evacuation") != "critical"
    ):
        flags.add("up:needs.evacuation")
    if PATTERNS["hypo"].search(msg) and PATTERNS["no_sugar"].search(msg) and nds.get("food") != "critical":
        flags.add("up:needs.food")
    if (
        PATTERNS["anaph"].search(msg)
        and PATTERNS["no_med"].search(msg)
        and nds.get("medication") != "critical"
        and nds.get("medication") != "no"
    ):
        flags.add("up:needs.medication")
    if PATTERNS["unresponsive"].search(msg) and med.get("unconscious") != "critical":
        flags.add("up:medical.unconscious")

    # 2 targeted over-escalation FP slots (downgrade "critical" -> "yes" only if Gemini predicts "yes")
    if haz.get("cold") == "critical" and med.get("hypothermia") != "critical":
        flags.add("down:hazards.cold")
    if med.get("infant") == "critical":
        flags.add("down:medical.infant")

    return flags


def query_gemini_one(
    client: genai.Client,
    system_prompt: str,
    schema: Dict[str, Any],
    msg: str,
) -> Dict[str, Any]:
    for attempt in range(4):
        try:
            resp = client.models.generate_content(
                model=MODEL_ID,
                contents=msg,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0.0,
                    response_mime_type="application/json",
                    response_json_schema=schema,
                ),
            )
            return json.loads(resp.text)
        except Exception as exc:
            if attempt == 3:
                print(f"  WARN: Gemini failed after 4 attempts ({exc}); keeping original row", flush=True)
                return {}
            time.sleep(2.0 * (attempt + 1))
    return {}


def main() -> int:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not set")

    system_prompt = json.loads(JOB_DESC_PATH.read_text(encoding="utf-8"))["task_description"]
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    train_rows = [json.loads(l) for l in TRAIN_IN.open("r", encoding="utf-8") if l.strip()]

    candidates: List[Tuple[int, str, Dict[str, Any], Set[str]]] = []
    for idx, row in enumerate(train_rows):
        msg = row["messages"][-2]["content"]
        lbl = json.loads(row["messages"][-1]["content"])
        flags = find_candidate_flags(msg, lbl)
        if flags:
            candidates.append((idx, msg, lbl, flags))

    print(f"Loaded {len(train_rows)} train rows; found {len(candidates)} candidate rows for consensus check.", flush=True)
    flag_counts = Counter(f for _, _, _, fs in candidates for f in fs)
    for k, v in sorted(flag_counts.items()):
        print(f"  candidate {k:26s}: {v}", flush=True)

    client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=45_000))
    t0 = time.time()
    gem_preds: Dict[int, Dict[str, Any]] = {}

    def _work(item: Tuple[int, str, Dict[str, Any], Set[str]]) -> Tuple[int, Dict[str, Any]]:
        idx, msg, _, _ = item
        return idx, query_gemini_one(client, system_prompt, schema, msg)

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(_work, c) for c in candidates]
        done = 0
        for fut in concurrent.futures.as_completed(futs):
            idx, pred = fut.result()
            gem_preds[idx] = pred
            done += 1
            if done % 25 == 0 or done == len(candidates):
                print(f"  Gemini consensus progress: {done}/{len(candidates)} ({time.time()-t0:.1f}s)", flush=True)

    patch_counts = Counter()
    audit_entries: List[Dict[str, Any]] = []
    out_rows: List[Dict[str, Any]] = []
    skipped_clinical = 0

    cand_map = {idx: flags for idx, _, _, flags in candidates}

    for idx, row in enumerate(train_rows):
        if idx not in cand_map:
            out_rows.append(row)
            continue

        msg = row["messages"][-2]["content"]
        lbl = json.loads(row["messages"][-1]["content"])
        gpred = gem_preds.get(idx, {})
        flags = cand_map[idx]
        applied: List[str] = []

        # Clone sections safely
        new_lbl = json.loads(json.dumps(lbl))
        for flag in sorted(flags):
            direction, field = flag.split(":", 1)
            sec, key = field.split(".", 1)
            g_val = (gpred.get(sec) or {}).get(key, "unknown")
            old_val = (new_lbl.get(sec) or {}).get(key, "unknown")

            if direction == "up" and g_val == "critical" and old_val != "critical":
                new_lbl.setdefault(sec, {})[key] = "critical"
                applied.append(f"{field}:{old_val}->critical")
                patch_counts[f"up:{field}"] += 1
            elif direction == "down" and g_val == "yes" and old_val == "critical":
                new_lbl.setdefault(sec, {})[key] = "yes"
                applied.append(f"{field}:critical->yes")
                patch_counts[f"down:{field}"] += 1

        if applied:
            canon = canonicalize_label(new_lbl)
            valid_urgs = allowed_urgencies(canon)
            if canon["urgency"] not in valid_urgs:
                canon["urgency"] = valid_urgs[-1]
            errs = validate_clinical_and_urgency(canon, message=msg)
            if errs:
                # Never introduce a clinical rule violation; keep original row intact
                skipped_clinical += 1
                out_rows.append(row)
            else:
                new_row = json.loads(json.dumps(row))
                new_row["messages"][-1]["content"] = serialize_canonical_json(canon)
                out_rows.append(new_row)
                audit_entries.append(
                    {
                        "row_idx": idx,
                        "applied": applied,
                        "old_urg": lbl.get("urgency"),
                        "new_urg": canon.get("urgency"),
                        "msg": msg[:200],
                    }
                )
        else:
            out_rows.append(row)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with (OUT_DIR / "train.jsonl").open("w", encoding="utf-8") as fh:
        for r in out_rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    (OUT_DIR / "test.jsonl").write_bytes(TEST_IN.read_bytes())
    (OUT_DIR / "job_description.json").write_bytes(JOB_DESC_PATH.read_bytes())
    (OUT_DIR / "config.yaml").write_bytes(CONFIG_IN.read_bytes())

    with AUDIT_LOG.open("w", encoding="utf-8") as fh:
        for e in audit_entries:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")

    print(f"\n=== R6 Consensus Purification Complete ({time.time()-t0:.1f}s) ===", flush=True)
    print(f"Total rows written: {len(out_rows)} (patched {len(audit_entries)} rows, skipped_clinical={skipped_clinical})", flush=True)
    for k, v in sorted(patch_counts.items()):
        print(f"  patched {k:28s}: {v}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
