"""Deterministic 5-language keyword/rule baseline extractor (Row 1 of Scoreboard, EVAL.md §5).

Covers German (DE), English (EN), Ukrainian (UK), Turkish (TR), and Arabic (AR) using pure regex
and lexical heuristics with zero ML/LLM dependencies. Emits canonical 10-key JSON.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.schema_utils import allowed_urgencies, canonicalize_label, serialize_canonical_json
from eval.score import aggregate_scores, score_single

# Number words -> int (small household counts)
_NUMBER_WORDS: Dict[str, int] = {
    "alone": 1, "allein": 1, "alleine": 1, "сама": 1, "сам": 1, "один": 1, "одна": 1, "yalnız": 1, "tek": 1, "وحده": 1, "وحدها": 1,
    "two": 2, "couple": 2, "zwei": 2, "zu zweit": 2, "двоє": 2, "вдвох": 2, "iki": 2, "شخصان": 2, "اثنان": 2,
    "three": 3, "drei": 3, "zu dritt": 3, "троє": 3, "üç": 3, "ثلاثة": 3,
    "four": 4, "vier": 4, "zu viert": 4, "четверо": 4, "dört": 4, "أربعة": 4,
    "five": 5, "fünf": 5, "п'ятеро": 5, "beş": 5, "خمسة": 5,
    "six": 6, "sechs": 6, "шестеро": 6, "altı": 6, "ستة": 6,
}

_CRIT_MOD_RE = re.compile(
    r"(?:empty|leer|out\b|ran out|no more|dead|dying|failing|left\b|hour|min|minuten|stunde|порожн|немає|закінч|вистачить на|bitti|bitmek|kalmadı|نفد|ستنتهي|ستنطفئ|heavy|heavily|stark|сильн|çok|شديد|بشدة|labour|labor|wehen|перейми|الولادة|not waking|nicht.*wach|unconscious|непритом|bilinci|فاقد)",
    re.IGNORECASE,
)

_NEG_SUPPLY_RE = re.compile(
    r"(?:enough|plenty|have\b|don'?t need|do not need|no need|genug|haben wir|brauche.*nicht|keine sorge|вистачає|є\b|не потрібн|var\b|gerekmiyor|yok\b|لدينا|عندنا|كافٍ|لا نحتاج|لا أحتاج)",
    re.IGNORECASE,
)


def _extract_people(text: str) -> Optional[int]:
    tl = text.lower()
    # Explicit "N people / Personen / kişiyiz / أشخاص / осіб"
    m = re.search(
        r"\b(\d{1,2})\s*(?:people|persons|adults|kids|of us|personen|leute|erwachsene|осіб|дорослих|людей|kişi|kişiyiz|أشخاص|بالغين)\b",
        tl,
    )
    if m:
        val = int(m.group(1))
        return min(val, 15) if val >= 1 else None
    if re.search(r"(?:family of|familie von|عائلة من)\s*(\d+|two|three|four|five|six|خمسة|أربعة|ثلاثة)", tl):
        m2 = re.search(r"(?:family of|familie von|عائلة من)\s*(\d+|two|three|four|five|six|خمسة|أربعة|ثلاثة)", tl)
        tok = m2.group(1) if m2 else ""
        if tok.isdigit():
            return min(int(tok), 15)
        return _NUMBER_WORDS.get(tok)
    for phrase, num in _NUMBER_WORDS.items():
        if re.search(rf"(?:^|\W){re.escape(phrase)}(?:$|\W)", tl):
            # Avoid picking up "2 hours" or "3 days" or "1. OG"
            if phrase in ("two", "three", "four", "five", "six", "zwei", "drei", "vier", "fünf", "sechs", "iki", "üç", "dört", "beş"):
                if re.search(
                    rf"\b{re.escape(phrase)}\s*(?:people|adults|of us|personen|leute|erwachsene|kişi|kişiyiz|yetişkin)",
                    tl,
                ):
                    return num
            else:
                return num
    return None


def _extract_floor(text: str) -> Optional[int]:
    tl = text.lower()
    if re.search(r"(?:basement|keller|souterrain|підвал|bodrum|قبو|-1)", tl):
        return -1
    if re.search(r"(?:ground floor|\beg\b|erdgeschoss|zemin kat|الطابق الأرضي)", tl):
        return 0
    m = re.search(
        r"(?:\b(\d{1,2})\s*(?:st|nd|rd|th)?\s*(?:floor|og|stock|поверх|kat|etage)\b|(?:floor|поверх|etage)\s*(\d{1,2})\b)",
        tl,
    )
    if m:
        num = int(m.group(1) or m.group(2))
        if -1 <= num <= 61:
            return num
    # Word floors in EN/AR/UK
    word_floors = [
        (r"(?:first floor|1\.\s*(?:og|stock|kat)|перш\w*\s+поверх|الطابق الأول)", 1),
        (r"(?:second floor|2\.\s*(?:og|stock|kat)|друг\w*\s+поверх|الطابق الثاني)", 2),
        (r"(?:third floor|3\.\s*(?:og|stock|kat)|трет\w*\s+поверх|الطابق الثالث)", 3),
        (r"(?:fourth floor|4\.\s*(?:og|stock|kat)|четверт\w*\s+поверх|الطابق الرابع)", 4),
        (r"(?:fifth floor|5\.\s*(?:og|stock|kat)|п'ят\w*\s+поверх|الطابق الخامس)", 5),
        (r"(?:sixth floor|6\.\s*(?:og|stock|kat)|шост\w*\s+поверх|الطابق السادس)", 6),
        (r"(?:seventh floor|7\.\s*(?:og|stock|kat)|сьом\w*\s+поверх|الطابق السابع)", 7),
        (r"(?:eighth floor|8\.\s*(?:og|stock|kat)|восьм\w*\s+поверх|الطابق الثامن)", 8),
        (r"(?:ninth floor|9\.\s*(?:og|stock|kat)|дев'ят\w*\s+поверх|الطابق التاسع)", 9),
    ]
    for pat, fl in word_floors:
        if re.search(pat, tl):
            return fl
    return None


def _extract_building_part(text: str) -> str:
    tl = text.lower()
    if re.search(r"(?:hinterhaus|rear building|arka bina|المبنى الخلفي)", tl):
        return "rear"
    if re.search(r"(?:vorderhaus|front building|ön bina|المبنى الأمامي)", tl):
        return "front"
    if re.search(r"(?:seitenflügel|side wing|yan kanat|бічне крило)", tl):
        return "side_wing"
    if re.search(r"(?:courtyard|hof\b|дворовий|avlu)", tl):
        return "courtyard"
    return "unknown"


def _extract_lift(text: str) -> str:
    tl = text.lower()
    if re.search(r"(?:kein aufzug|no lift|no elevator|ліфта немає|asansör yok|لا يوجد مصعد)", tl):
        return "none"
    if re.search(
        r"(?:lift|elevator|aufzug|ліфт|asansör|المصعد).{0,25}(?:broken|dead|out|not working|kaputt|defekt|ausgefallen|не працює|çalışmıyor|bozuk|معطل)",
        tl,
    ):
        return "broken"
    if re.search(r"(?:lift|elevator|aufzug|ліфт|asansör|المصعد).{0,20}(?:working|funktioniert|працює|çalışıyor|يعمل)", tl):
        return "working"
    return "unknown"


def _extract_mobility(text: str) -> str:
    tl = text.lower()
    if re.search(r"(?:trapped|eingeklemmt|verschüttet|завален|mahsur|محاصر)", tl):
        return "trapped"
    if re.search(r"(?:bedbound|bettlägerig|лежач|yatağa bağımlı|طريح الفراش)", tl):
        return "bedbound"
    if re.search(r"(?:wheelchair|rollstuhl|e-rolli|електроколяс|коляс|sandalye|كرسي متحرك)", tl):
        return "wheelchair"
    if re.search(r"(?:can'?t do stairs|cannot walk|не може ходити|gestürzt|merdivenden düştü|needs help)", tl):
        return "needs_help"
    return "unknown"


def extract_keyword_rules(message: str) -> Dict[str, Any]:
    """Deterministically extract a canonical 10-key JSON dict using 5-language keyword rules."""
    tl = message.lower()
    med: Dict[str, str] = {}
    haz: Dict[str, str] = {}
    nds: Dict[str, str] = {}
    didnt_fit = False

    has_crit_cue = bool(_CRIT_MOD_RE.search(tl))
    has_neg_cue = bool(_NEG_SUPPLY_RE.search(tl))

    # Medical keywords
    if re.search(r"(?:insulin|humalog|інсулін|insülin|أنسولين|هومالوغ)", tl):
        if re.search(r"(?:enough|genug|вистачає|yeterince|يكفي|مخزون)", tl):
            med["insulin"] = "yes"
            nds["medication"] = "no"
        elif has_crit_cue:
            med["insulin"] = "critical"
            nds["medication"] = "critical"
        else:
            med["insulin"] = "yes"

    if re.search(r"(?:dialys|діаліз|diyaliz|غسيل الكلى)", tl):
        med["dialysis"] = "critical" if re.search(r"(?:missed|seansı vardı|пропусти|فوّت)", tl) else "yes"

    if re.search(r"(?:oxygen|sauerstoff|кисн|oksijen|أكسجين)", tl):
        med["oxygen"] = "critical" if has_crit_cue else "yes"

    if re.search(r"(?:concentrator|konzentrator|концентратор|ventilat|beatmung|апарат швл|bipap|cpap|solunum cihaz|solunum makine|جهاز تنفس)", tl):
        med["powered_device"] = "critical" if has_crit_cue else "yes"
        nds["power"] = "critical" if has_crit_cue else "yes"

    if re.search(r"(?:heart|herz|серц|kalp|القلب)", tl):
        med["cardiac"] = "yes"

    if re.search(r"(?:asthma|short of breath|schlecht atmet|breath|диха|nefes|نفسه ضيق)", tl):
        if "powered_device" not in med:
            med["breathing"] = "critical" if has_crit_cue or "ضيق" in tl or "schlecht atmet" in tl else "yes"

    if re.search(r"(?:unconscious|nicht.*wach|непритом|bilinci kapan|فاقد الوعي)", tl):
        med["unconscious"] = "critical"

    if re.search(r"(?:bleed|blut|кров|kanıyor|نزيف)", tl):
        med["bleeding"] = "critical" if has_crit_cue else "yes"

    if re.search(r"(?:broken|fracture|gebrochen|перелом|kırık|كسر)", tl):
        med["fracture"] = "yes"

    if re.search(r"(?:burn|verbrann|опік|yanık|احترق|حروق)", tl):
        med["burns"] = "critical" if has_crit_cue else "yes"

    if re.search(r"(?:pregnant|schwanger|вагітн|hamile|حامل|wehen|labour|labor|перейми|الولادة)", tl):
        med["pregnancy"] = "critical" if re.search(r"(?:wehen|labour|labor|перейми|الولادة|contractions)", tl) else "yes"

    if re.search(r"(?:baby|infant|newborn|month|months|säugling|малюк|немовля|місяц|bebek|bebeğ|aylık|رضيع|عمره شهر)", tl):
        med["infant"] = "yes"

    if re.search(r"(?:elderly|old lady|opa|oma|бабуся|дідусь|yaşlı|dedem|78|89|90)", tl):
        med["elderly_frail"] = "yes"

    if re.search(r"(?:inhaler|інгалятор)", tl):
        med["medication_other"] = "critical" if has_crit_cue else "yes"
        if has_crit_cue:
            nds["medication"] = "critical"

    # Hazards
    if re.search(r"(?:cold|freezing|kalt|eiskalt|холод|мерзн|soğuk|buz gibi|بارد|9 degrees|7 grad|8 градус)", tl):
        haz["cold"] = "yes"
        nds.setdefault("heat", "yes")

    if re.search(r"(?:gas\b|газ|gaz\b|غاز)", tl) and re.search(r"(?:smell|geruch|пахне|koku|رائحة)", tl):
        haz["gas"] = "critical"

    if re.search(r"(?:smoke|rauch|дим|duman|دخان)", tl):
        haz["smoke_co"] = "critical" if "unconscious" in med else "yes"

    if re.search(r"(?:flood|wasser.*steigt|затоп|su bastı|فيضان)", tl):
        haz["water"] = "yes"

    if re.search(r"(?:fire|feuer|пожеж|yangın|حريق)", tl):
        haz["fire"] = "critical"

    # Needs + simple explicit negation
    if re.search(r"(?:information|any news|when.*power|wann.*strom|info|чи є пункт|інформац|bilgi|ne zaman|معلومات|متى تعود)", tl):
        nds["information"] = "yes"

    if re.search(r"(?:water|wasser|вод|su\b|suyumuz|ماء)", tl):
        if re.search(r"(?:have.*water|don'?t need.*water|wasser.*haben|вода є|достатньо води|suyumuz.*var|لدينا ماء|عندنا ماء|لا نحتاج ماء)", tl):
            nds["water"] = "no"
        elif "water" not in haz and re.search(r"(?:need.*water|no water|brauche.*wasser|закінчується.*вод|немає.*вод|su lazım|su bitti|نحتاج ماء|أحتاج.*ماء)", tl):
            nds["water"] = "yes"

    if re.search(r"(?:food|essen|їж|yiyecek|gıda|mama|طعام)", tl):
        if re.search(r"(?:have.*food|don'?t need.*food|essen für|їжа є|достатньо.*їж|yiyeceğimiz.*var|gıda gerekmiyor|عندنا.*طعام|لدينا طعام)", tl):
            nds["food"] = "no"
        elif re.search(r"(?:mama\w*\s+bitti|formula.*out)", tl):
            nds["food"] = "critical"
        elif re.search(r"(?:need.*food|немає.*їж)", tl):
            nds["food"] = "yes"

    if re.search(r"(?:power|strom|battery|akku|електрик|аккумулятор|акумулятор|batarya|elektrik|بطارية|كهرباء)", tl):
        if "power" not in nds and re.search(r"(?:leer|dead|empty|need.*power|brauchen strom|потрібна електрик|bitti|فارغة|شحن)", tl):
            nds["power"] = "yes"

    if re.search(r"(?:evacuat|kommen.*nicht raus|не можемо.*винести)", tl):
        nds["evacuation"] = "yes"

    if re.search(r"(?:transport|no trams|auto springt nicht|ulaşım yok|لا توجد سيارة|транспорт)", tl):
        nds["transport"] = "critical" if ("dialysis" in med or med.get("pregnancy") == "critical") else "yes"

    # Hypoglycemia / unreachable neighbour -> didnt_fit
    if re.search(r"(?:low blood sugar|unterzucker|впав цукор|kan şekeri düştü|هبوط السكر|kapıyı açmıyor)", tl):
        didnt_fit = True

    mobility = _extract_mobility(message)
    floor = _extract_floor(message)
    building_part = _extract_building_part(message)
    lift = _extract_lift(message)
    people = _extract_people(message)

    draft = {
        "people": people,
        "medical": med,
        "hazards": haz,
        "needs": nds,
        "mobility": mobility,
        "floor": floor,
        "building_part": building_part,
        "lift": lift,
        "didnt_fit": didnt_fit,
        "urgency": 0,
    }
    urgs = allowed_urgencies(draft)
    # Pick highest if acute hypoglycemia cue, else minimum valid deterministic urgency
    if didnt_fit and re.search(r"(?:low blood sugar|unterzucker|впав цукор|kan şekeri düştü|هبوط السكر)", tl):
        draft["urgency"] = 3
    elif didnt_fit and 2 in urgs:
        draft["urgency"] = 2
    else:
        draft["urgency"] = urgs[0]

    return canonicalize_label(draft)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run deterministic 5-language keyword rules baseline.")
    parser.add_argument("--in", dest="in_path", type=Path, required=True, help="Input JSONL (gold or Distil messages)")
    parser.add_argument("--out", dest="out_path", type=Path, default=None, help="Optional output predictions JSONL")
    parser.add_argument("--score", action="store_true", help="Score predictions against gold labels")
    args = parser.parse_args(argv)

    rows = [json.loads(l) for l in args.in_path.open("r", encoding="utf-8") if l.strip()]
    preds: List[Dict[str, Any]] = []
    scored: List[Dict[str, Any]] = []
    langs: List[str] = []

    for idx, row in enumerate(rows):
        if "message" in row:
            msg = row["message"]
            gold = row.get("label")
            lang = row.get("lang", "unknown")
            tag = row.get("tag") or row.get("slice")
        else:
            msg = next((m["content"] for m in row["messages"] if m["role"] == "user"), "")
            asst = next((m["content"] for m in row["messages"] if m["role"] == "assistant"), "{}")
            gold = json.loads(asst)
            lang = row.get("lang", "unknown")
            tag = row.get("tag")

        pred = extract_keyword_rules(msg)
        pred_str = serialize_canonical_json(pred)
        preds.append({"id": row.get("id", f"row_{idx}"), "prediction": pred_str})
        if args.score and gold is not None:
            scored.append(score_single(gold, pred_str, message=msg, tag=tag))
            langs.append(lang)

    if args.out_path:
        args.out_path.parent.mkdir(parents=True, exist_ok=True)
        with args.out_path.open("w", encoding="utf-8") as fh:
            for p in preds:
                fh.write(json.dumps(p, ensure_ascii=False) + "\n")

    if args.score:
        print(json.dumps(aggregate_scores(scored, langs=langs, n_bootstrap=1000), indent=2, ensure_ascii=False))
    else:
        print(f"Generated {len(preds)} predictions.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
