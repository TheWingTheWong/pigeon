"""Upstream RescueCodec v2 rule-extractor adapter for PIGEON (Scoreboard Row 2, EVAL.md §5).

Upstream attribution:
- Repository: https://github.com/denishotii/RescueCodec
- License: Apache-2.0 (see upstream LICENSE)
- Pinned reference commit: a3a7f4655f6c64426b80ae7f37bc2ca1ded4dd2e

Strictly runs RescueCodec's unmodified upstream German/English rule extractor
(`rescuecodec.engine.extract` backed by `spec/vocab/sar.yaml`) and faithfully maps
the resulting RescueCodec v2 canonical message (`found`, `request`, `hazard`, `mayday`,
`sector`, or `text` fallback) onto PIGEON's 10-key JSON schema with ZERO custom rules
or hand-tweaks added to RescueCodec.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.schema_utils import canonicalize_label, serialize_canonical_json
from eval.score import _load_gold_row, aggregate_scores, score_single

UPSTREAM_REPO_URL = "https://github.com/denishotii/RescueCodec"
UPSTREAM_LICENSE = "Apache-2.0"
DEFAULT_RESCUECODEC_DIR = Path(os.environ.get("RESCUECODEC_DIR", "/tmp/rescuecodec_upstream"))


def detect_lang(text: str) -> str:
    """Deterministic script + lexical language detector for DE/EN/UK/TR/AR."""
    if re.search(r"[\u0600-\u06FF]", text):
        return "ar"
    if re.search(r"[\u0400-\u04FF]", text):
        return "uk"
    tl = text.lower()
    tr_chars = len(re.findall(r"[ğışİı]", text))
    tr_words = len(
        re.findall(
            r"\b(merhaba|selam|lutfen|lütfen|yardim|yardım|elektrik|asansor|asansör|kisi|kişi|"
            r"kisiyiz|kişiyiz|soguk|soğuk|yok|var|degil|değil|ilac|ilaç|komsu|komşu|bina|arka|"
            r"zemin|kat|katta|anne|annem|baba|babam|bebek|cok|çok|biz|ama|ve|icin|için|su|yemek|"
            r"isitma|ısıtma|esim|eşim|yangin|yangın|nefes|cocuklar|çocuklar|evde|bir|ben|benim|"
            r"bizim|kadin|kadın|adam|yasli|yaşlı|hasta|kanama|duman|gaz|kalmadi|kalmadı|bitti|"
            r"kapali|kapalı|acilen)\b",
            tl,
        )
    )
    de_words = len(
        re.findall(
            r"\b(hallo|moin|guten|bitte|hilfe|wir|sind|ist|nicht|kein|keine|haben|strom|wohnung|"
            r"kalt|wasser|essen|aufzug|kaputt|etage|stock|hinterhaus|vorderhaus|seitenflügel|"
            r"seitenfluegel|erdgeschoss|mutter|vater|oma|opa|kind|kinder|arzt|brauchen|und|der|"
            r"die|das|im|mit|aber|seit|hier|noch|schon|sehr|auf|zu|für|fuer|bei|von|aus|nach|ich|"
            r"mein|meine|uns|alles|gut|niemand|kann|muss|also|weil|oder|wenn|dass)\b",
            tl,
        )
    )
    en_words = len(
        re.findall(
            r"\b(hello|hi|please|help|we|are|is|not|no|have|got|power|flat|apartment|cold|water|"
            r"food|lift|elevator|broken|floor|building|mother|father|mom|mum|baby|need|needs|and|"
            r"the|in|with|but|since|here|still|very|on|to|for|my|our|she|he|they|there|this|that|"
            r"from|fine|nobody|hurt|dark|stairs|upstairs|downstairs|cannot|cant|dont)\b",
            tl,
        )
    )
    scores = {"tr": tr_words + tr_chars, "de": de_words, "en": en_words}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "unknown"


def _load_upstream_rescuecodec(rescuecodec_dir: Path):
    """Import upstream `rescuecodec.engine.extract` and `rescuecodec.v2.codes` unmodified."""
    if not rescuecodec_dir.exists():
        raise FileNotFoundError(
            f"Upstream RescueCodec directory not found: {rescuecodec_dir}. "
            f"Clone {UPSTREAM_REPO_URL} into {rescuecodec_dir} first."
        )
    rc_str = str(rescuecodec_dir.resolve())
    if rc_str not in sys.path:
        sys.path.insert(0, rc_str)
    from rescuecodec.engine import extract as rc_extract  # type: ignore
    from rescuecodec.v2 import codes as rc_codes  # type: ignore

    return rc_extract, rc_codes


def _git_rev_parse(repo_dir: Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return out.strip()
    except Exception:
        return "unknown"


def map_rescuecodec_to_pigeon(extraction: Any, rc_codes: Any) -> Dict[str, Any]:
    """Faithfully map an upstream RescueCodec Extraction onto PIGEON's canonical 10-key schema.

    Every populated field comes strictly from RescueCodec's own `extraction.message` and
    `extraction.unsupported` output. RescueCodec SAR has no floor, building_part, or lift
    concepts, so those remain unknown (`null` / `"unknown"`).
    """
    people: Optional[int] = None
    medical: Dict[str, str] = {}
    hazards: Dict[str, str] = {}
    needs: Dict[str, str] = {}
    mobility = "unknown"
    floor: Optional[int] = None
    building_part = "unknown"
    lift = "unknown"
    didnt_fit = False

    msg = extraction.message or {}
    body_type = extraction.type

    # Map RescueCodec priority (1=routine..4=critical) directly to PIGEON urgency (0..3).
    prio_name = msg.get("priority") or rc_codes.DEFAULT_PRIORITY.get(body_type or "text", "normal")
    urgency = max(0, min(3, rc_codes.PRIORITY.get(prio_name, 2) - 1))

    if extraction.unsupported or not body_type or body_type == "text":
        # RescueCodec explicitly declared the message unsupported by its structured SAR schemas
        # and fell back to plain text.
        didnt_fit = True
        return canonicalize_label(
            {
                "people": people,
                "medical": medical,
                "hazards": hazards,
                "needs": needs,
                "mobility": mobility,
                "floor": floor,
                "building_part": building_part,
                "lift": lift,
                "didnt_fit": didnt_fit,
                "urgency": urgency,
            }
        )

    body = msg.get(body_type, {}) or {}
    is_critical = prio_name == "critical"

    if body_type == "found":
        # RescueCodec `found` represents 1 person when `count` is omitted, or `count` persons (>=2).
        raw_count = body.get("count", 1)
        if isinstance(raw_count, int) and raw_count >= 1:
            if raw_count > 15:
                people = 15
                didnt_fit = True
            else:
                people = raw_count

        age = body.get("age")
        if age == "senior":
            medical["elderly_frail"] = "yes"

        cons = body.get("consciousness")
        if cons == "unconscious":
            medical["unconscious"] = "critical"
        elif cons == "conscious":
            medical["unconscious"] = "no"
        elif cons == "confused":
            didnt_fit = True

        breath = body.get("breathing")
        if breath == "none":
            medical["breathing"] = "critical"
        elif breath == "difficult":
            medical["breathing"] = "critical" if is_critical else "yes"
        elif breath == "normal":
            medical["breathing"] = "no"

        mob = body.get("mobility")
        if mob == "walks":
            mobility = "ok"
        elif mob == "cannot_walk":
            mobility = "needs_help"
        elif mob == "trapped":
            mobility = "trapped"

        sev_val = "critical" if is_critical else "yes"
        for inj in body.get("injuries", []):
            if inj == "hypothermia":
                medical["hypothermia"] = sev_val
            elif inj == "bleeding":
                medical["bleeding"] = sev_val
            elif inj == "fracture":
                medical["fracture"] = "yes"
            elif inj == "cardiac":
                medical["cardiac"] = sev_val
            elif inj == "burn":
                medical["burns"] = sev_val
            else:
                # head, spine, exhaustion, heat, allergy, other -> no direct PIGEON slot
                didnt_fit = True

        for need in body.get("needs", []):
            if need == "warmth":
                needs["heat"] = "yes"
            elif need == "water":
                needs["water"] = "yes"
            elif need == "food":
                needs["food"] = "yes"
            elif need == "radio":
                needs["power"] = "yes"
            elif need == "oxygen":
                medical["oxygen"] = sev_val
            elif need in ("stretcher", "helicopter", "vehicle"):
                needs["transport"] = "yes"
            elif need == "rope":
                needs["evacuation"] = "yes"
            else:
                # medic, first_aid, aed, light, other -> no direct PIGEON slot
                didnt_fit = True

    elif body_type == "request":
        req_urg = body.get("urgency")
        if req_urg == "now":
            urgency = max(urgency, 3)
        elif req_urg == "soon":
            urgency = max(urgency, 2)
        elif req_urg == "later" and "priority" not in msg:
            urgency = 0

        req_level = "critical" if (req_urg == "now" or is_critical) else "yes"
        res = body.get("resource")
        if res == "water":
            needs["water"] = req_level
        elif res == "food":
            needs["food"] = req_level
        elif res == "warmth":
            needs["heat"] = req_level
        elif res == "batteries":
            needs["power"] = req_level
        elif res in ("stretcher", "vehicle", "ambulance", "helicopter"):
            needs["transport"] = req_level
        elif res == "rope_team":
            needs["evacuation"] = req_level
        else:
            # medic, searchers, dog_team, drone, light, fire_brigade, other
            didnt_fit = True

    elif body_type == "hazard":
        sev = body.get("severity")
        if sev == "high":
            urgency = max(urgency, 3)
        elif sev == "medium":
            urgency = max(urgency, 2)
        elif sev == "low" and "priority" not in msg:
            urgency = 1
        haz_level = "critical" if (sev == "high" or is_critical) else "yes"
        kind = body.get("kind")
        if kind == "water":
            hazards["water"] = haz_level
        elif kind == "fire":
            hazards["fire"] = haz_level
        elif kind == "ice":
            hazards["cold"] = haz_level
        elif kind == "power_line":
            hazards["electrical"] = haz_level
        elif kind in ("rockfall", "cliff", "blocked_path"):
            hazards["structural"] = haz_level
        else:
            # animal, hunting, weather, other
            didnt_fit = True

    elif body_type == "mayday":
        urgency = 3
        persons = body.get("persons")
        if isinstance(persons, int) and persons >= 1:
            if persons > 15:
                people = 15
                didnt_fit = True
            else:
                people = persons
        reason = body.get("reason")
        if reason == "trapped":
            mobility = "trapped"
        elif reason == "threat":
            hazards["violence"] = "critical"
        elif reason:
            didnt_fit = True

    elif body_type == "sector":
        didnt_fit = True

    return canonicalize_label(
        {
            "people": people,
            "medical": medical,
            "hazards": hazards,
            "needs": needs,
            "mobility": mobility,
            "floor": floor,
            "building_part": building_part,
            "lift": lift,
            "didnt_fit": didnt_fit,
            "urgency": urgency,
        }
    )


def _percentile(sorted_vals: List[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((p / 100.0) * (len(sorted_vals) - 1)))))
    return round(sorted_vals[idx], 3)


def evaluate_dataset(
    gold_path: Path,
    rescuecodec_dir: Path,
    allowed_langs: Iterable[str] = ("de", "en"),
    out_dir: Optional[Path] = None,
    n_bootstrap: int = 10_000,
) -> Dict[str, Any]:
    rc_extract, rc_codes = _load_upstream_rescuecodec(rescuecodec_dir)
    commit_sha = _git_rev_parse(rescuecodec_dir)
    lang_set = {l.strip().lower() for l in allowed_langs if l.strip()}

    rows = [json.loads(line) for line in gold_path.open("r", encoding="utf-8") if line.strip()]
    lang_counts_all: Counter = Counter()
    rc_type_counts: Counter = Counter()
    rc_unsupported_reasons: Counter = Counter()

    scored: List[Dict[str, Any]] = []
    langs: List[str] = []
    latencies_ms: List[float] = []
    pred_records: List[Dict[str, Any]] = []

    for idx, row in enumerate(rows):
        gold_lbl, msg, row_lang, tag = _load_gold_row(row)
        lang = row_lang if row_lang and row_lang != "unknown" else detect_lang(msg)
        lang_counts_all[lang] += 1
        if lang not in lang_set:
            continue

        t0 = time.perf_counter()
        rc_res = rc_extract(msg, lang=lang)
        mapped = map_rescuecodec_to_pigeon(rc_res, rc_codes)
        pred_str = serialize_canonical_json(mapped)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        latencies_ms.append(elapsed_ms)

        if rc_res.unsupported:
            rc_unsupported_reasons[rc_res.reason or "unknown"] += 1
        else:
            rc_type_counts[rc_res.type or "unknown"] += 1

        sc = score_single(gold_lbl, pred_str, message=msg, tag=tag)
        scored.append(sc)
        langs.append(lang)
        pred_records.append(
            {
                "id": row.get("id", f"row_{idx}"),
                "source_row_index": idx,
                "lang": lang,
                "latency_ms": elapsed_ms,
                "rescuecodec_unsupported": rc_res.unsupported,
                "rescuecodec_reason": rc_res.reason,
                "rescuecodec_type": rc_res.type,
                "rescuecodec_message": rc_res.message,
                "prediction": pred_str,
                "fixes_needed": sc["fixes_needed"],
                "complete": sc["complete"],
                "strict_safety": sc["strict_safety"],
                "safety_failures": sc["safety_failures"],
            }
        )

    summary = aggregate_scores(scored, langs=langs, n_bootstrap=n_bootstrap)
    lat_sorted = sorted(latencies_ms)
    report: Dict[str, Any] = {
        "system": "RescueCodec Upstream (v2 SAR rule extractor)",
        "scoreboard_row": "Row 2",
        "upstream": {
            "repo": UPSTREAM_REPO_URL,
            "commit": commit_sha,
            "license": UPSTREAM_LICENSE,
            "spec_version": rc_codes.SPEC_VERSION,
            "extractor": "rescuecodec.engine.extract (spec/vocab/sar.yaml, unmodified)",
        },
        "gold": str(gold_path),
        "total_gold_rows": len(rows),
        "gold_lang_distribution": dict(sorted(lang_counts_all.items())),
        "evaluated_langs": sorted(lang_set),
        "evaluated_n": len(scored),
        "rescuecodec_coverage": {
            "structured_count": sum(rc_type_counts.values()),
            "unsupported_text_fallback_count": sum(rc_unsupported_reasons.values()),
            "structured_by_type": dict(sorted(rc_type_counts.items())),
            "unsupported_by_reason": dict(sorted(rc_unsupported_reasons.items())),
        },
        "latency_ms": {
            "p50": _percentile(lat_sorted, 50),
            "p95": _percentile(lat_sorted, 95),
            "mean": round(sum(latencies_ms) / len(latencies_ms), 3) if latencies_ms else 0.0,
            "max": round(max(latencies_ms), 3) if latencies_ms else 0.0,
        },
        "metrics": summary,
    }

    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        preds_path = out_dir / "preds_de_en.jsonl"
        with preds_path.open("w", encoding="utf-8") as fh:
            for rec in pred_records:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        report_path = out_dir / "report.json"
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run upstream RescueCodec v2 rules (Apache-2.0) on DE/EN subset and score with eval/score.py."
    )
    parser.add_argument("--gold", type=Path, required=True, help="Gold JSONL dataset (e.g. distil/set_a_clean.jsonl)")
    parser.add_argument(
        "--rescuecodec-dir",
        type=Path,
        default=DEFAULT_RESCUECODEC_DIR,
        help="Path to upstream RescueCodec git checkout (default: /tmp/rescuecodec_upstream)",
    )
    parser.add_argument("--langs", type=str, default="de,en", help="Comma-separated languages to evaluate (default: de,en)")
    parser.add_argument("--out-dir", type=Path, default=None, help="Directory to write report.json and preds_de_en.jsonl")
    parser.add_argument("--bootstrap", type=int, default=10_000, help="Bootstrap resamples for 95% CIs")
    args = parser.parse_args(argv)

    langs = [x.strip() for x in args.langs.split(",") if x.strip()]
    report = evaluate_dataset(
        gold_path=args.gold,
        rescuecodec_dir=args.rescuecodec_dir,
        allowed_langs=langs,
        out_dir=args.out_dir,
        n_bootstrap=args.bootstrap,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
