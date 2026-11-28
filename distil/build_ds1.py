"""Deterministic DS1 seed cleaner & stage-space generator for PIGEON (EVAL.md §2.2).

Reads /Users/ansorjonjuraev/distilllabshack/prep/seeds_draft.jsonl, applies every frozen fix,
writes distil/ds1/train.jsonl (Distil two-turn format, exact 10-key causal order with urgency LAST,
alphabetical sub-keys), writes stage/space.jsonl (33 stage combinations), and validates every single
row through eval.check_leakage and eval.audit_data.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.audit_data import audit_file
from eval.check_leakage import STAGE_CARD_TEMPLATES, check_jsonl_file
from eval.schema_utils import canonicalize_label, serialize_canonical_json, validate_clinical_and_urgency, validate_schema

SEEDS_DRAFT_PATH = Path("/Users/ansorjonjuraev/distilllabshack/prep/seeds_draft.jsonl")
DS1_TRAIN_PATH = REPO_ROOT / "distil" / "ds1" / "train.jsonl"
DS1_CLEAN_META_PATH = REPO_ROOT / "distil" / "seeds_clean_annotated.jsonl"
STAGE_SPACE_PATH = REPO_ROOT / "stage" / "space.jsonl"

QUARANTINED_DELETE_IDS = frozenset({"uk1", "en1"})


def apply_seed_fixes(seed: Dict[str, Any]) -> Dict[str, Any] | None:
    """Apply every exact fix mandated by EVAL.md §2.2. Returns None for deleted/quarantined seeds."""
    sid = seed["id"]
    if sid in QUARANTINED_DELETE_IDS:
        return None

    msg = seed["message"]
    lbl = dict(seed["label"])
    lbl["medical"] = dict(lbl.get("medical", {}))
    lbl["hazards"] = dict(lbl.get("hazards", {}))
    lbl["needs"] = dict(lbl.get("needs", {}))

    if sid == "ar5":
        # Rewrite: father, Humalog vial ran out yesterday, no pharmacy (NOT Olena clone!)
        msg = (
            "أبي مريض بالسكري، قارورة الهومالوغ نفدت أمس ولا توجد أي صيدلية مفتوحة في الحي. "
            "الطابق السادس، المبنى الأمامي."
        )
        lbl = {
            "people": None,
            "medical": {"insulin": "critical"},
            "hazards": {},
            "needs": {"medication": "critical"},
            "mobility": "unknown",
            "floor": 6,
            "building_part": "front",
            "lift": "unknown",
            "didnt_fit": False,
            "urgency": 3,
        }

    elif sid == "de1":
        # Drop hypothermia (cold room without bodily cold signs) and bedbound (acute unresponsiveness in bed)
        lbl["medical"].pop("hypothermia", None)
        lbl["mobility"] = "unknown"

    elif sid == "ar1":
        # Home ventilator battery failing -> powered_device="critical" + needs.power="critical"; drop breathing
        lbl["medical"].pop("breathing", None)

    elif sid == "de3":
        # E-wheelchair is mobility="wheelchair" + needs.power="yes", NEVER powered_device!
        # Stuck upstairs needing evacuation -> urgency 2 (within hours; "Kein Notfall" = not urgency 3)
        lbl["medical"].pop("powered_device", None)
        lbl["mobility"] = "wheelchair"
        lbl["needs"]["power"] = "yes"
        lbl["needs"]["evacuation"] = "yes"
        lbl["urgency"] = 2

    elif sid == "en5":
        # Missed dialysis without collapse -> dialysis="critical", transport="critical", elderly_frail="yes", urgency=2
        lbl["urgency"] = 2

    elif sid == "tr1":
        # Missed dialysis without collapse -> dialysis="critical", transport="critical", urgency=2
        lbl["urgency"] = 2

    elif sid == "tr2":
        # Infant formula ran out without bodily distress -> infant="yes", needs.food="critical", power="yes", urgency=2
        # Matches EVAL.md §1.3 deterministic urgency table ("urgent formula shortage" -> 2; infant="critical" -> 3)
        lbl["medical"]["infant"] = "yes"
        lbl["needs"]["food"] = "critical"
        lbl["needs"]["power"] = "yes"
        lbl["urgency"] = 2

    elif sid == "tr5":
        # Affected person is the unreachable elderly neighbour; NEVER copy uninvolved sender's "we have meds/heat"
        lbl["needs"] = {}
        lbl["medical"] = {"elderly_frail": "yes"}
        lbl["didnt_fit"] = True
        lbl["urgency"] = 2

    elif sid == "ar4":
        # Drop "ولا نحتاج شيئًا الآن" ("we need nothing right now") contradiction
        msg = "عندنا ماء وطعام، لكن ابني عمره شهر والبيت بارد جدًا."
        lbl["medical"] = {"infant": "yes"}
        lbl["hazards"] = {"cold": "yes"}
        lbl["needs"] = {"food": "no", "heat": "yes", "water": "no"}
        lbl["urgency"] = 2

    elif sid == "uk6":
        # Post-stroke bedbound father needing evacuation -> fully captured by bedbound + evacuation -> didnt_fit=false
        lbl["didnt_fit"] = False
        lbl["urgency"] = 2

    elif sid == "en2":
        # Clean check-in (urgency=0 must have no non-info yes needs/hazards)
        msg = "We're ok and warm enough with blankets. 2 adults, ground floor. We have water and food. Any news when the power comes back?"
        lbl = {
            "people": 2,
            "medical": {},
            "hazards": {},
            "needs": {"food": "no", "information": "yes", "water": "no"},
            "mobility": "unknown",
            "floor": 0,
            "building_part": "unknown",
            "lift": "unknown",
            "didnt_fit": False,
            "urgency": 0,
        }

    elif sid == "uk2":
        # Clean check-in keeping pet-excluded counting ("Двоє дорослих і собака" -> people: 2)
        msg = "У нас все добре, в квартирі ще тепло. Двоє дорослих і собака. Чи є пункт допомоги поруч, де можна дізнатися новини?"
        lbl = {
            "people": 2,
            "medical": {},
            "hazards": {},
            "needs": {"information": "yes"},
            "mobility": "unknown",
            "floor": None,
            "building_part": "unknown",
            "lift": "unknown",
            "didnt_fit": False,
            "urgency": 0,
        }

    elif sid == "ar2":
        # Clean check-in (info only, no heat need)
        msg = "نحن بخير، فقط نحتاج معلومات متى تعود الكهرباء. عائلة من خمسة أشخاص."
        lbl = {
            "people": 5,
            "medical": {},
            "hazards": {},
            "needs": {"information": "yes"},
            "mobility": "unknown",
            "floor": None,
            "building_part": "unknown",
            "lift": "unknown",
            "didnt_fit": False,
            "urgency": 0,
        }

    canon = canonicalize_label(lbl)
    return {
        "id": sid,
        "lang": seed["lang"],
        "slice": seed["slice"],
        "message": msg,
        "label": canon,
    }


def build_stage_space(out_path: Path = STAGE_SPACE_PATH) -> List[Dict[str, Any]]:
    """Build all 33 stage combinations (11 floors [2..12] x 3 cards [pen_empty, pen_full, sugar_low])."""
    en_glosses = {
        "pen_empty": (
            "Please help. Mum is on insulin, her last pen is empty, the pharmacy is closed and we can't get a new one. "
            "Floor {floor}, the lift doesn't work, she can't do stairs. There are four of us, the baby is freezing."
        ),
        "pen_full": (
            "Mum is on insulin, but we have enough pens, we don't need medication. "
            "Floor {floor}, the lift doesn't work, she can't do stairs. There are four of us, the flat is cold, the baby is freezing."
        ),
        "sugar_low": (
            "Please help. Mum's blood sugar dropped sharply, she is shaking and sweating, she needs something sweet. "
            "Floor {floor}, the lift doesn't work, she can't do stairs. There are four of us, the baby is freezing."
        ),
    }

    rows: List[Dict[str, Any]] = []
    for card in ("pen_empty", "pen_full", "sugar_low"):
        for floor in range(2, 13):
            uk_text = STAGE_CARD_TEMPLATES[card].format(floor=floor)
            en_gloss = en_glosses[card].format(floor=floor)
            if card == "pen_empty":
                lbl = canonicalize_label(
                    {
                        "people": 4,
                        "medical": {"infant": "yes", "insulin": "critical"},
                        "hazards": {"cold": "yes"},
                        "needs": {"heat": "yes", "medication": "critical"},
                        "mobility": "needs_help",
                        "floor": floor,
                        "building_part": "unknown",
                        "lift": "broken",
                        "didnt_fit": False,
                        "urgency": 3,
                    }
                )
            elif card == "pen_full":
                lbl = canonicalize_label(
                    {
                        "people": 4,
                        "medical": {"infant": "yes", "insulin": "yes"},
                        "hazards": {"cold": "yes"},
                        "needs": {"heat": "yes", "medication": "no"},
                        "mobility": "needs_help",
                        "floor": floor,
                        "building_part": "unknown",
                        "lift": "broken",
                        "didnt_fit": False,
                        "urgency": 2,
                    }
                )
            else:  # sugar_low
                lbl = canonicalize_label(
                    {
                        "people": 4,
                        "medical": {"infant": "yes"},
                        "hazards": {"cold": "yes"},
                        "needs": {"heat": "yes"},
                        "mobility": "needs_help",
                        "floor": floor,
                        "building_part": "unknown",
                        "lift": "broken",
                        "didnt_fit": True,
                        "urgency": 3,
                    }
                )

            # Sanity-verify every stage gold label against our own schema + clinical validator!
            s_errs = validate_schema(lbl, require_key_order=True)
            c_errs = validate_clinical_and_urgency(lbl, message=uk_text)
            if s_errs or c_errs:
                raise RuntimeError(f"Stage card {card} f{floor} invalid: {s_errs + c_errs}")

            rows.append(
                {
                    "id": f"stage_{card}_f{floor}",
                    "card": card,
                    "floor": floor,
                    "lang": "uk",
                    "native_uk_verified": False,
                    "message": uk_text,
                    "en_gloss": en_gloss,
                    "label": lbl,
                }
            )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return rows


def build_ds1(
    src_path: Path = SEEDS_DRAFT_PATH,
    out_train_path: Path = DS1_TRAIN_PATH,
    out_meta_path: Path = DS1_CLEAN_META_PATH,
) -> int:
    raw_seeds = [json.loads(line) for line in src_path.open("r", encoding="utf-8") if line.strip()]
    cleaned: List[Dict[str, Any]] = []
    for s in raw_seeds:
        fixed = apply_seed_fixes(s)
        if fixed is not None:
            cleaned.append(fixed)

    out_train_path.parent.mkdir(parents=True, exist_ok=True)
    with out_train_path.open("w", encoding="utf-8") as f_train, out_meta_path.open("w", encoding="utf-8") as f_meta:
        for item in cleaned:
            asst_json = serialize_canonical_json(item["label"])
            distil_row = {
                "messages": [
                    {"role": "user", "content": item["message"]},
                    {"role": "assistant", "content": asst_json},
                ]
            }
            f_train.write(json.dumps(distil_row, ensure_ascii=False) + "\n")
            f_meta.write(json.dumps(item, ensure_ascii=False) + "\n")

    # Build stage space so quarantine check covers it too
    stage_rows = build_stage_space(STAGE_SPACE_PATH)
    print(f"Wrote {len(stage_rows)} stage combinations to {STAGE_SPACE_PATH}")

    # Verify leakage = 0 and audit = 100% pass
    total_l, leak_violations = check_jsonl_file(out_train_path, extra_quarantine=STAGE_SPACE_PATH)
    if leak_violations:
        print(f"ERROR: {len(leak_violations)} leakage violations in {out_train_path}!", file=sys.stderr)
        for v in leak_violations:
            print(" ", v, file=sys.stderr)
        return 1

    audit_summary = audit_file(out_train_path, extra_quarantine=STAGE_SPACE_PATH, require_key_order=True)
    if audit_summary["rejected"] > 0:
        print(f"ERROR: {audit_summary['rejected']} audit rejections in {out_train_path}!", file=sys.stderr)
        for item in audit_summary["rejected_sample"]:
            print(" ", item, file=sys.stderr)
        return 1

    print(
        f"SUCCESS: Built {out_train_path} ({len(cleaned)} clean gold seeds; "
        f"leakage=0/{total_l}, audit={audit_summary['kept']}/{audit_summary['total']} PASS)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(build_ds1())
