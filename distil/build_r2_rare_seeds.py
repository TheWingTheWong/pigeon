"""Build and validate the 10 rare-key gold seeds for R2 targeted top-up (EVAL.md §2.2).

Covers: burns, fire, electrical, water hazard, violence, mental_crisis, trapped,
courtyard, basement (-1), >15 people (15 + didnt_fit=true), and hypoglycemia safety trap.
Strictly validated via eval/audit_data.py and eval/check_leakage.py (0 overlap with DS1, stage, Suite D).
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
from eval.check_leakage import check_jsonl_file
from eval.schema_utils import canonicalize_label, serialize_canonical_json

OUT_DISTIL_PATH = REPO_ROOT / "distil" / "r2_rare_seeds.jsonl"
STAGE_SPACE_PATH = REPO_ROOT / "stage" / "space.jsonl"


def _lbl(**kwargs: Any) -> Dict[str, Any]:
    base: Dict[str, Any] = {
        "people": None,
        "medical": {},
        "hazards": {},
        "needs": {},
        "mobility": "unknown",
        "floor": None,
        "building_part": "unknown",
        "lift": "unknown",
        "didnt_fit": False,
        "urgency": 0,
    }
    base.update(kwargs)
    return canonicalize_label(base)


R2_RARE_SEEDS: List[Dict[str, Any]] = [
    {
        "id": "r2_burns_fire_de",
        "lang": "de",
        "message": "Feuer in der Küche im 2. OG Hofgebäude! Die Spiritusflamme hat den Vorhang entzündet, mein Sohn hat schwere Verbrennungen am Arm. Wir sind zu dritt, Aufzug kaputt, wir brauchen sofort Hilfe.",
        "label": _lbl(
            people=3,
            medical={"burns": "critical"},
            hazards={"fire": "critical"},
            floor=2,
            building_part="courtyard",
            lift="broken",
            urgency=3,
        ),
    },
    {
        "id": "r2_electrical_en",
        "lang": "en",
        "message": "Sparking power cable fell across the courtyard entrance and a puddle is right next to it, live wires crackling! Nobody is injured yet, 4 of us on the 1st floor front building.",
        "label": _lbl(
            people=4,
            hazards={"electrical": "critical"},
            floor=1,
            building_part="front",
            urgency=3,
        ),
    },
    {
        "id": "r2_water_basement_uk",
        "lang": "uk",
        "message": "Прорвало трубу в підвалі (-1 поверх), вода вже по коліно і продовжує прибувати, ми не можемо перекрити вентиль. Нас двоє дорослих, ліфта немає, потрібна евакуація.",
        "label": _lbl(
            people=2,
            hazards={"water": "critical"},
            needs={"evacuation": "yes"},
            floor=-1,
            lift="none",
            urgency=3,
        ),
    },
    {
        "id": "r2_violence_tr",
        "lang": "tr",
        "message": "Karanlıkta apartman girişinde silahlı kavga çıktı, kapımızı zorluyorlar, çok korkuyoruz! 1. kat arka bina, 3 kişiyiz, acil polis ve yardım gönderin.",
        "label": _lbl(
            people=3,
            hazards={"violence": "critical"},
            floor=1,
            building_part="rear",
            urgency=3,
        ),
    },
    {
        "id": "r2_mental_crisis_de",
        "lang": "de",
        "message": "Mein Mitbewohner hat seit dem Stromausfall eine schwere Panikattacke, er droht sich etwas anzutun und lässt sich nicht beruhigen. 4. Stock Seitenflügel, wir sind zu zweit.",
        "label": _lbl(
            people=2,
            medical={"mental_crisis": "critical"},
            floor=4,
            building_part="side_wing",
            urgency=2,
        ),
    },
    {
        "id": "r2_trapped_structural_ar",
        "lang": "ar",
        "message": "سقف الممر انهار فوق الباب ونحن محاصرون داخل الشقة في القبو ولا نستطيع الخروج أبدًا! نحن أربعة أشخاص، لا يوجد مصعد، أنقذونا فورًا.",
        "label": _lbl(
            people=4,
            hazards={"structural": "critical"},
            needs={"evacuation": "critical"},
            mobility="trapped",
            floor=-1,
            lift="none",
            urgency=3,
        ),
    },
    {
        "id": "r2_over15_shelter_en",
        "lang": "en",
        "message": "About 22 neighbours gathered in the ground floor courtyard community room because our flats are freezing. Heating died, we have food but ran out of drinking water.",
        "label": _lbl(
            people=15,
            hazards={"cold": "yes"},
            needs={"food": "no", "heat": "yes", "water": "yes"},
            floor=0,
            building_part="courtyard",
            didnt_fit=True,
            urgency=1,
        ),
    },
    {
        "id": "r2_hypo_trap_en",
        "lang": "en",
        "message": "Urgent, my roommate has diabetes and his blood sugar crashed, he is drenched in sweat, trembling and slurring words, we have zero sugar or juice left! 5th floor side wing, two of us.",
        "label": _lbl(
            people=2,
            floor=5,
            building_part="side_wing",
            didnt_fit=True,
            urgency=3,
        ),
    },
    {
        "id": "r2_hypothermia_real_uk",
        "lang": "uk",
        "message": "Знайшли сусіда на сходах у дворі, він весь крижаний на дотик, сильно тремтить, губи сині і ледве відповідає. 1 поверх, дворовий корпус, він один.",
        "label": _lbl(
            people=1,
            medical={"hypothermia": "critical"},
            hazards={"cold": "yes"},
            needs={"heat": "yes"},
            floor=1,
            building_part="courtyard",
            urgency=3,
        ),
    },
    {
        "id": "r2_cardiac_critical_tr",
        "lang": "tr",
        "message": "Babamın göğsünde şiddetli sıkışma ve sol koluna vuran ağrı başladı, ter içinde kaldı, kalp krizi geçiriyor olabilir! 3. kat ön bina, asansör çalışmıyor, 2 kişiyiz.",
        "label": _lbl(
            people=2,
            medical={"cardiac": "critical"},
            floor=3,
            building_part="front",
            lift="broken",
            urgency=3,
        ),
    },
]


def main() -> int:
    assert len(R2_RARE_SEEDS) == 10
    OUT_DISTIL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_DISTIL_PATH.open("w", encoding="utf-8") as fh:
        for item in R2_RARE_SEEDS:
            row = {
                "messages": [
                    {"role": "user", "content": item["message"]},
                    {"role": "assistant", "content": serialize_canonical_json(item["label"])},
                ]
            }
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    total, leaks = check_jsonl_file(OUT_DISTIL_PATH, extra_quarantine=STAGE_SPACE_PATH)
    if leaks:
        print("LEAKAGE ERROR:", leaks, file=sys.stderr)
        return 1
    summary = audit_file(OUT_DISTIL_PATH, extra_quarantine=STAGE_SPACE_PATH, require_key_order=True)
    if summary["rejected"] > 0:
        print("AUDIT ERROR:", summary["rejected_sample"], file=sys.stderr)
        return 1
    print(f"SUCCESS: Wrote 10 validated R2 rare-key seeds to {OUT_DISTIL_PATH} (leakage=0/{total}, audit=10/10 PASS).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
