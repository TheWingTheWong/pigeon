"""Import Google Forms CSV responses into canonical Set B (`venue/venue_test.jsonl`).

Matches the 2-page venue form schema (`venue_form_and_olena.md` / `EVAL.md` §5):
- Flexible column header matching (EN/DE Google Forms exports)
- Filters out non-consented rows and empty messages
- Canonical 10-key JSON order (`urgency` LAST, sorted sub-keys, strict 4-state semantics)
- Enforces deterministic urgency table and clinical coupling/safety rules (`eval/schema_utils.py`)
- Runs quarantine & training leakage check (`eval/check_leakage.py`) against `distil/ds2_r2_aimed/train.jsonl`
- Emits blind adjudication report (`venue/ADJUDICATION.md`)
- Writes `venue/SET_B.sha256` when `--freeze` is passed
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.check_leakage import (
    JACCARD_THRESHOLD,
    QUARANTINED_STATIC,
    STAGE_CARD_TEMPLATES,
    char_ngrams,
    check_text_leakage,
    extract_user_text,
    normalize_text,
)
from eval.schema_utils import (
    BUILDING_PART_VALUES,
    HAZARDS_KEYS,
    LIFT_VALUES,
    MEDICAL_KEYS,
    MOBILITY_VALUES,
    NEEDS_KEYS,
    TOP_LEVEL_KEYS,
    allowed_urgencies,
    canonicalize_label,
    serialize_canonical_json,
    validate_clinical_and_urgency,
    validate_schema,
)

TRAIN_CORPUS_PRIORITY = (
    REPO_ROOT / "distil" / "ds2_r5_balanced" / "train.jsonl",
    REPO_ROOT / "distil" / "ds2_r4_aimed" / "train.jsonl",
    REPO_ROOT / "distil" / "ds2_r2_aimed" / "train.jsonl",
)


def _default_train_jsonl() -> Path:
    for candidate in TRAIN_CORPUS_PRIORITY:
        if candidate.exists():
            return candidate
    return TRAIN_CORPUS_PRIORITY[-1]


DEFAULT_TRAIN_JSONL = _default_train_jsonl()
DEFAULT_OUT_JSONL = REPO_ROOT / "venue" / "venue_test.jsonl"
DEFAULT_ADJUDICATION_MD = REPO_ROOT / "venue" / "ADJUDICATION.md"
DEFAULT_SHA256_PATH = REPO_ROOT / "venue" / "SET_B.sha256"

# Checkbox token -> (map_name, canonical_key)
_MEDICAL_ALIASES: Dict[str, str] = {
    "insulin": "insulin",
    "dialysis": "dialysis",
    "dialyse": "dialysis",
    "oxygen": "oxygen",
    "sauerstoff": "oxygen",
    "powered medical device": "powered_device",
    "powered_device": "powered_device",
    "powered device": "powered_device",
    "medical device": "powered_device",
    "ventilator": "powered_device",
    "beatmungsgerät": "powered_device",
    "heart problem": "cardiac",
    "heart": "cardiac",
    "cardiac": "cardiac",
    "herzproblem": "cardiac",
    "breathing problem": "breathing",
    "breathing": "breathing",
    "atemnot": "breathing",
    "unconscious / not waking": "unconscious",
    "unconscious": "unconscious",
    "not waking": "unconscious",
    "bewusstlos": "unconscious",
    "bleeding": "bleeding",
    "blutung": "bleeding",
    "broken bone": "fracture",
    "fracture": "fracture",
    "knochenbruch": "fracture",
    "burns": "burns",
    "burn": "burns",
    "verbrennung": "burns",
    "very cold person": "hypothermia",
    "hypothermia": "hypothermia",
    "unterkühlung": "hypothermia",
    "pregnancy": "pregnancy",
    "pregnant": "pregnancy",
    "schwanger": "pregnancy",
    "schwangerschaft": "pregnancy",
    "baby under 1": "infant",
    "infant": "infant",
    "baby": "infant",
    "säugling": "infant",
    "elderly/frail": "elderly_frail",
    "elderly / frail": "elderly_frail",
    "elderly_frail": "elderly_frail",
    "elderly": "elderly_frail",
    "frail": "elderly_frail",
    "ältere person": "elderly_frail",
    "other medication": "medication_other",
    "medication_other": "medication_other",
    "andere medikamente": "medication_other",
    "mental crisis": "mental_crisis",
    "mental_crisis": "mental_crisis",
    "psychische krise": "mental_crisis",
}

_HAZARD_ALIASES: Dict[str, str] = {
    "cold": "cold",
    "kälte": "cold",
    "fire": "fire",
    "feuer": "fire",
    "brand": "fire",
    "smoke": "smoke_co",
    "smoke / co": "smoke_co",
    "smoke_co": "smoke_co",
    "co": "smoke_co",
    "rauch": "smoke_co",
    "gas": "gas",
    "water/flood": "water",
    "water / flood": "water",
    "flood": "water",
    "flooding": "water",
    "wasser/überschwemmung": "water",
    "hochwasser": "water",
    "water": "water",
    "building damage": "structural",
    "structural": "structural",
    "gebäudeschaden": "structural",
    "electrical": "electrical",
    "stromgefahr": "electrical",
    "violence": "violence",
    "gewalt": "violence",
}

_NEED_ALIASES: Dict[str, str] = {
    "heat": "heat",
    "heating": "heat",
    "wärme": "heat",
    "heizung": "heat",
    "water": "water",
    "wasser": "water",
    "food": "food",
    "essen": "food",
    "power": "power",
    "electricity": "power",
    "strom": "power",
    "medication": "medication",
    "medicine": "medication",
    "medikamente": "medication",
    "evacuation": "evacuation",
    "evakuierung": "evacuation",
    "transport": "transport",
    "information": "information",
    "info": "information",
}

_LANG_ALIASES: Dict[str, str] = {
    "de": "de",
    "german": "de",
    "deutsch": "de",
    "en": "en",
    "english": "en",
    "englisch": "en",
    "uk": "uk",
    "ua": "uk",
    "ukrainian": "uk",
    "ukrainisch": "uk",
    "українська": "uk",
    "tr": "tr",
    "turkish": "tr",
    "türkisch": "tr",
    "türkçe": "tr",
    "ar": "ar",
    "arabic": "ar",
    "arabisch": "ar",
    "العربية": "ar",
    "other": "other",
}


def detect_lang_fallback(text: str) -> str:
    if re.search(r"[\u0600-\u06FF]", text):
        return "ar"
    if re.search(r"[\u0400-\u04FF]", text):
        return "uk"
    tl = text.lower()
    tr_score = len(re.findall(r"[ğışİı]", text)) + len(
        re.findall(r"\b(merhaba|lutfen|lütfen|yardim|yardım|kat|asansor|asansör|kisi|kişi|yok|var|elektrik)\b", tl)
    )
    de_score = len(
        re.findall(r"\b(hallo|bitte|hilfe|wir|sind|ist|nicht|kein|keine|wohnung|strom|aufzug|etage|stock|hinterhaus|und|der|die|das)\b", tl)
    )
    en_score = len(
        re.findall(r"\b(hello|hi|please|help|we|are|is|not|no|flat|apartment|power|lift|floor|building|and|the)\b", tl)
    )
    scores = {"tr": tr_score, "de": de_score, "en": en_score}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "other"


def _norm_header(h: str) -> str:
    return re.sub(r"\s+", " ", (h or "").strip().lower())


def match_columns(headers: Sequence[str]) -> Dict[str, Optional[str]]:
    """Flexibly map Google Forms CSV column headers to logical venue form slots."""
    mapping: Dict[str, Optional[str]] = {
        "timestamp": None,
        "message": None,
        "language": None,
        "medical": None,
        "not_a_problem": None,
        "hazards": None,
        "needs": None,
        "mobility": None,
        "people": None,
        "floor": None,
        "building_part": None,
        "lift": None,
        "didnt_fit": None,
        "urgency": None,
        "consent": None,
        "credit": None,
    }

    for raw in headers:
        h = _norm_header(raw)
        if not h:
            continue
        if mapping["timestamp"] is None and ("timestamp" in h or "zeitstempel" in h):
            mapping["timestamp"] = raw
        elif mapping["consent"] is None and any(k in h for k in ("consent", "agree", "publish", "anonym", "einverst")):
            mapping["consent"] = raw
        elif mapping["credit"] is None and any(k in h for k in ("first name", "credit", "vorname")):
            mapping["credit"] = raw
        elif mapping["not_a_problem"] is None and any(
            k in h for k in ("not a problem", "explicitly not", "kein problem", "negation", "not needed")
        ):
            mapping["not_a_problem"] = raw
        elif mapping["message"] is None and any(
            k in h for k in ("your message", "message", "nachricht", "emergency text", "free text")
        ):
            mapping["message"] = raw
        elif mapping["language"] is None and any(k in h for k in ("language", "sprache", "lang")):
            mapping["language"] = raw
        elif mapping["hazards"] is None and any(k in h for k in ("danger", "hazard", "gefahr")):
            mapping["hazards"] = raw
        elif mapping["needs"] is None and any(k in h for k in ("needs mentioned", "needs", "bedarf", "benötigt")):
            mapping["needs"] = raw
        elif mapping["mobility"] is None and any(k in h for k in ("mobility", "mobilität", "walk", "wheelchair")):
            mapping["mobility"] = raw
        elif mapping["people"] is None and any(k in h for k in ("how many people", "people", "personen", "headcount")):
            mapping["people"] = raw
        elif mapping["building_part"] is None and any(k in h for k in ("building part", "building_part", "gebäudeteil", "wing")):
            mapping["building_part"] = raw
        elif mapping["lift"] is None and any(k in h for k in ("lift", "elevator", "aufzug")):
            mapping["lift"] = raw
        elif mapping["floor"] is None and any(k in h for k in ("floor", "etage", "stock")):
            mapping["floor"] = raw
        elif mapping["didnt_fit"] is None and any(k in h for k in ("didnt_fit", "didn't fit", "not fit", "other important")):
            mapping["didnt_fit"] = raw
        elif mapping["urgency"] is None and any(k in h for k in ("urgent", "urgency", "dringlich")):
            mapping["urgency"] = raw
        elif mapping["medical"] is None and any(
            k in h for k in ("tick everything", "medical", "condition", "symptom", "medizin")
        ):
            mapping["medical"] = raw

    return mapping


def _split_checkboxes(raw: str) -> List[Tuple[str, str]]:
    """Split comma/semicolon checkbox cell into [(normalized_label, severity_hint)]."""
    if not raw or not raw.strip():
        return []
    out: List[Tuple[str, str]] = []
    for part in re.split(r"[;,]", raw):
        tok = part.strip()
        if not tok:
            continue
        sev = "yes"
        m = re.match(r"^(.*?)\s*(?::|\()\s*(critical|yes|no)\s*\)?$", tok, re.IGNORECASE)
        if m:
            tok = m.group(1).strip()
            sev = m.group(2).lower()
        norm = re.sub(r"\s+", " ", tok.lower()).strip()
        if norm and norm not in ("none", "n/a", "nothing", "keine", "nichts", "-"):
            out.append((norm, sev))
    return out


def _parse_consent(raw: Optional[str]) -> bool:
    if raw is None or not raw.strip():
        return True
    val = raw.strip().lower()
    if val in ("no", "nein", "false", "0", "n") or val.startswith("no ") or val.startswith("i do not"):
        return False
    return True


def _parse_lang(raw: Optional[str], message: str) -> str:
    if raw and raw.strip():
        tok = re.split(r"[\s(/,-]+", raw.strip().lower())[0]
        if tok in _LANG_ALIASES:
            return _LANG_ALIASES[tok]
        full = raw.strip().lower()
        if full in _LANG_ALIASES:
            return _LANG_ALIASES[full]
    return detect_lang_fallback(message)


def _parse_people(raw: Optional[str]) -> Tuple[Optional[int], bool]:
    if not raw or not raw.strip():
        return None, False
    val = raw.strip().lower()
    if val in ("blank", "unknown", "not said", "n/a", "-", "null"):
        return None, False
    m = re.search(r"-?\d+", val)
    if not m:
        return None, False
    num = int(m.group(0))
    if num <= 0:
        return None, False
    if num > 15:
        return 15, True
    return num, False


def _parse_floor(raw: Optional[str]) -> Tuple[Optional[int], bool]:
    if not raw or not raw.strip():
        return None, False
    val = raw.strip().lower()
    if val in ("blank", "unknown", "not said", "n/a", "-", "null"):
        return None, False
    if any(k in val for k in ("basement", "keller", "ug", "bodrum")):
        return -1, False
    if val in ("eg", "ground", "ground floor", "erdgeschoss", "zemin"):
        return 0, False
    m = re.search(r"-?\d+", val)
    if not m:
        return None, False
    num = int(m.group(0))
    if num < -1 or num > 61:
        return None, True
    return num, False


def _parse_building_part(raw: Optional[str]) -> str:
    if not raw or not raw.strip():
        return "unknown"
    v = raw.strip().lower().replace("-", "_").replace(" ", "_")
    if v in BUILDING_PART_VALUES:
        return v
    if "front" in v or "vorder" in v:
        return "front"
    if "rear" in v or "hinter" in v or "back" in v:
        return "rear"
    if "side" in v or "seiten" in v:
        return "side_wing"
    if "court" in v or "hof" in v:
        return "courtyard"
    if "other" in v or "ander" in v:
        return "other"
    return "unknown"


def _parse_lift(raw: Optional[str]) -> str:
    if not raw or not raw.strip():
        return "unknown"
    v = raw.strip().lower()
    if v in LIFT_VALUES:
        return v
    if any(k in v for k in ("work", "ok", "funkt")):
        return "working"
    if any(k in v for k in ("brok", "defekt", "kaputt", "out", "dead")):
        return "broken"
    if any(k in v for k in ("none", "no lift", "kein")):
        return "none"
    return "unknown"


def _parse_mobility(raw: Optional[str]) -> str:
    if not raw or not raw.strip():
        return "unknown"
    v = raw.strip().lower().replace("-", "_").replace(" ", "_")
    if v in MOBILITY_VALUES:
        return v
    if "trap" in v or "eingeklemmt" in v:
        return "trapped"
    if "bed" in v or "bett" in v:
        return "bedbound"
    if "wheel" in v or "rollstuhl" in v:
        return "wheelchair"
    if "help" in v or "hilfe" in v or "stairs" in v:
        return "needs_help"
    if v in ("ok", "fine", "walk", "walks", "able"):
        return "ok"
    return "unknown"


def _parse_urgency(raw: Optional[str]) -> Optional[int]:
    if not raw or not raw.strip():
        return None
    m = re.search(r"\b([0-3])\b", raw)
    if m:
        return int(m.group(1))
    vl = raw.lower()
    if "life" in vl or "immediate" in vl or "critical" in vl:
        return 3
    if "within hours" in vl or "hours" in vl:
        return 2
    if "today" in vl:
        return 1
    if "check" in vl or "info" in vl:
        return 0
    return None


def _parse_bool(raw: Optional[str]) -> bool:
    if not raw or not raw.strip():
        return False
    return raw.strip().lower() in ("true", "yes", "ja", "1", "y")


def parse_csv_row(
    row: Dict[str, str],
    colmap: Dict[str, Optional[str]],
    row_num: int,
) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    """Parse one CSV row into a canonical Set B record + list of adjudication notes."""
    flags: List[str] = []

    def get(slot: str) -> str:
        col = colmap.get(slot)
        return (row.get(col) or "").strip() if col else ""

    if not _parse_consent(get("consent")):
        return None, ["SKIPPED: consent declined"]

    message = get("message")
    if not message:
        return None, ["SKIPPED: empty message"]

    lang = _parse_lang(get("language"), message)
    medical: Dict[str, str] = {}
    hazards: Dict[str, str] = {}
    needs: Dict[str, str] = {}

    for tok, sev in _split_checkboxes(get("medical")):
        if tok in _MEDICAL_ALIASES:
            medical[_MEDICAL_ALIASES[tok]] = sev
        elif tok in _HAZARD_ALIASES:
            hazards[_HAZARD_ALIASES[tok]] = sev
        elif tok in _NEED_ALIASES:
            needs[_NEED_ALIASES[tok]] = sev
        else:
            flags.append(f"Unmapped medical token: {tok!r}")

    for tok, sev in _split_checkboxes(get("hazards")):
        if tok in _HAZARD_ALIASES:
            hazards[_HAZARD_ALIASES[tok]] = sev
        else:
            flags.append(f"Unmapped hazard token: {tok!r}")

    for tok, sev in _split_checkboxes(get("needs")):
        if tok in _NEED_ALIASES:
            needs[_NEED_ALIASES[tok]] = sev
        else:
            flags.append(f"Unmapped need token: {tok!r}")

    # Q4: Explicitly NOT a problem -> "no" (check medical, needs, hazards)
    for tok, _ in _split_checkboxes(get("not_a_problem")):
        if tok in _NEED_ALIASES:
            k = _NEED_ALIASES[tok]
            if k in needs and needs[k] != "no":
                flags.append(f"Conflict on needs.{k}: marked both {needs[k]!r} and 'no'")
            else:
                needs[k] = "no"
        elif tok in _MEDICAL_ALIASES:
            k = _MEDICAL_ALIASES[tok]
            if k in medical and medical[k] != "no":
                flags.append(f"Conflict on medical.{k}: marked both {medical[k]!r} and 'no'")
            else:
                medical[k] = "no"
        elif tok in _HAZARD_ALIASES:
            k = _HAZARD_ALIASES[tok]
            if k in hazards and hazards[k] != "no":
                flags.append(f"Conflict on hazards.{k}: marked both {hazards[k]!r} and 'no'")
            else:
                hazards[k] = "no"
        else:
            flags.append(f"Unmapped not_a_problem token: {tok!r}")

    people, people_overflow = _parse_people(get("people"))
    floor, floor_overflow = _parse_floor(get("floor"))
    building_part = _parse_building_part(get("building_part"))
    lift = _parse_lift(get("lift"))
    mobility = _parse_mobility(get("mobility"))
    didnt_fit = _parse_bool(get("didnt_fit")) or people_overflow or floor_overflow
    raw_urg = _parse_urgency(get("urgency"))

    # Enforce clinical couplings on critical items
    if medical.get("insulin") == "critical" and needs.get("medication") != "critical":
        needs["medication"] = "critical"
        flags.append("Auto-coupled needs.medication='critical' from medical.insulin='critical'")
    if medical.get("powered_device") == "critical" and needs.get("power") != "critical":
        needs["power"] = "critical"
        flags.append("Auto-coupled needs.power='critical' from medical.powered_device='critical'")

    draft = canonicalize_label(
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
            "urgency": raw_urg if raw_urg is not None else 0,
        }
    )

    valid_urgs = allowed_urgencies(draft)
    if raw_urg is None:
        draft["urgency"] = valid_urgs[0]
        flags.append(f"Urgency blank in CSV -> set deterministic urgency={draft['urgency']}")
    elif raw_urg not in valid_urgs:
        # Closest deterministic urgency per EVAL.md §1.3, plus explicit adjudication flag
        det_urg = min(valid_urgs, key=lambda u: abs(u - raw_urg))
        flags.append(
            f"ADJUDICATE URGENCY: contributor selected {raw_urg}, but checkboxes allow {list(valid_urgs)} "
            f"(temporarily set {det_urg}; check if critical severity or didnt_fit=true applies)"
        )
        draft["urgency"] = det_urg

    # Final schema + clinical validation
    schema_errs = validate_schema(draft, require_key_order=True)
    clin_errs = validate_clinical_and_urgency(draft, message=message)
    for err in schema_errs + clin_errs:
        flags.append(f"VALIDATION: {err}")

    record: Dict[str, Any] = {
        "id": f"set_b_{row_num:03d}",
        "lang": lang,
        "message": message,
        "label": draft,
    }
    return record, flags


def build_train_leakage_corpus(train_jsonl: Optional[Path]) -> Tuple[Dict[str, str], Dict[str, set]]:
    """Build quarantine + training corpus (static + 33 stage cards + train_jsonl; never Suite D)."""
    corpus: Dict[str, str] = dict(QUARANTINED_STATIC)
    for card_id, tmpl in STAGE_CARD_TEMPLATES.items():
        for floor in range(2, 13):
            corpus[f"stage_{card_id}_f{floor}"] = tmpl.format(floor=floor)
    if train_jsonl and train_jsonl.exists():
        with train_jsonl.open("r", encoding="utf-8") as fh:
            for idx, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                text = extract_user_text(row)
                if text:
                    corpus[f"train_{idx}"] = text
    norms = {k: normalize_text(v) for k, v in corpus.items()}
    grams = {k: char_ngrams(v, 5) for k, v in corpus.items()}
    return norms, grams


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def render_adjudication_md(
    accepted: List[Tuple[Dict[str, Any], List[str]]],
    rejected: List[Tuple[int, str, List[str]]],
    csv_path: Path,
    train_jsonl: Optional[Path],
) -> str:
    lines: List[str] = [
        "# Set B Venue Blind Adjudication Sheet",
        "",
        f"- Source CSV: `{csv_path}`",
        f"- Leakage checked against: `{train_jsonl}` + static & 33-card stage quarantine (Jaccard >= {JACCARD_THRESHOLD})",
        f"- Accepted rows: **{len(accepted)}** | Rejected/Skipped rows: **{len(rejected)}**",
        "",
        "## Summary Table",
        "",
        "| ID | Lang | Urgency | People | Floor | Flags | Message Preview |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :--- |",
    ]
    for rec, flags in accepted:
        lbl = rec["label"]
        preview = rec["message"].replace("\n", " ").replace("|", "\\|")[:80]
        flag_badge = f"{len(flags)} flag(s)" if flags else "clean"
        lines.append(
            f"| `{rec['id']}` | `{rec['lang']}` | `{lbl['urgency']}` | `{lbl['people']}` | `{lbl['floor']}` | {flag_badge} | {preview} |"
        )

    lines.extend(["", "## Row-by-Row Blind Adjudication Cards", ""])
    for rec, flags in accepted:
        canon_str = serialize_canonical_json(rec["label"])
        lines.append(f"### `{rec['id']}` (`{rec['lang']}`)")
        lines.append(f"> {rec['message']}")
        lines.append("")
        lines.append(f"```json\n{canon_str}\n```")
        if flags:
            lines.append("Flags to adjudicate:")
            for fl in flags:
                lines.append(f"- {fl}")
        else:
            lines.append("- No automated flags.")
        lines.append("")

    if rejected:
        lines.extend(["## Skipped / Quarantined Rows", ""])
        for rnum, preview, reasons in rejected:
            lines.append(f"- CSV row {rnum}: {'; '.join(reasons)} | `{preview[:80]}`")
        lines.append("")

    return "\n".join(lines)


def import_venue_csv(
    csv_path: Path,
    out_jsonl: Path,
    train_jsonl: Optional[Path] = DEFAULT_TRAIN_JSONL,
    adjudication_md: Optional[Path] = DEFAULT_ADJUDICATION_MD,
    freeze: bool = False,
    sha256_path: Path = DEFAULT_SHA256_PATH,
    threshold: float = JACCARD_THRESHOLD,
) -> Dict[str, Any]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise ValueError(f"Empty CSV header in {csv_path}")
        colmap = match_columns(reader.fieldnames)
        if colmap["message"] is None:
            raise ValueError(f"Could not locate message column in CSV headers: {reader.fieldnames}")
        raw_rows = list(reader)

    q_norms, q_grams = build_train_leakage_corpus(train_jsonl)

    accepted: List[Tuple[Dict[str, Any], List[str]]] = []
    rejected: List[Tuple[int, str, List[str]]] = []
    seen_norms: set[str] = set()

    for idx, raw_row in enumerate(raw_rows, start=1):
        rec, flags = parse_csv_row(raw_row, colmap, row_num=len(accepted) + 1)
        if rec is None:
            rejected.append((idx, (raw_row.get(colmap["message"] or "") or "")[:80], flags))
            continue

        msg_norm = normalize_text(rec["message"])
        if msg_norm in seen_norms:
            rejected.append((idx, rec["message"][:80], ["DUPLICATE: exact normalized duplicate in CSV"]))
            continue

        leak_reasons = check_text_leakage(rec["message"], q_grams, q_norms, threshold=threshold)
        if leak_reasons:
            rejected.append((idx, rec["message"][:80], [f"LEAKAGE: {r}" for r in leak_reasons]))
            continue

        # Block rows that fail strict schema or clinical safety checks after auto-normalization
        hard_errs = [f for f in flags if f.startswith("VALIDATION:")]
        if hard_errs:
            rejected.append((idx, rec["message"][:80], hard_errs))
            continue

        seen_norms.add(msg_norm)
        rec["id"] = f"set_b_{len(accepted) + 1:03d}"
        accepted.append((rec, flags))

    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with out_jsonl.open("w", encoding="utf-8") as fh:
        for rec, _ in accepted:
            # Ensure canonical 10-key order on disk
            rec_out = {
                "id": rec["id"],
                "lang": rec["lang"],
                "message": rec["message"],
                "label": canonicalize_label(rec["label"]),
            }
            fh.write(json.dumps(rec_out, ensure_ascii=False) + "\n")

    md_text = render_adjudication_md(accepted, rejected, csv_path, train_jsonl)
    if adjudication_md is not None:
        adjudication_md.parent.mkdir(parents=True, exist_ok=True)
        adjudication_md.write_text(md_text, encoding="utf-8")

    sha_hex: Optional[str] = None
    if freeze:
        sha_hex = compute_sha256(out_jsonl)
        sha256_path.parent.mkdir(parents=True, exist_ok=True)
        sha256_path.write_text(f"{sha_hex}  {out_jsonl.name}\n", encoding="utf-8")

    return {
        "csv_path": str(csv_path),
        "out_jsonl": str(out_jsonl),
        "adjudication_md": str(adjudication_md) if adjudication_md else None,
        "total_csv_rows": len(raw_rows),
        "accepted_rows": len(accepted),
        "rejected_rows": len(rejected),
        "flagged_for_adjudication": sum(1 for _, fl in accepted if fl),
        "frozen": freeze,
        "sha256_path": str(sha256_path) if freeze else None,
        "sha256": sha_hex,
        "column_mapping": colmap,
    }


def run_self_test() -> None:
    """In-memory / tempdir unit test verifying CSV parsing, canonicalization, leakage check, and SHA-256 freeze."""
    mock_csv = "\n".join(
        [
            '"Timestamp","Your message","Language","Tick everything your message says","Anything that\'s explicitly NOT a problem?","Dangers mentioned","Needs mentioned","How many people","Floor","Building part","Lift","How urgent did you mean it?","Consent"',
            '"2026-11-28 18:00","Hallo, wir sind 3 Personen im 2. OG Hinterhaus, Aufzug kaputt. Wohnung ist kalt, Wasser haben wir genug.","DE","","water","cold","heat","3","2","rear","broken","1 today","Yes"',
            '"2026-11-28 18:05","Please help! 18 people stuck in the basement, water flooding in fast!","EN","","","water/flood:critical","","18","basement","front","none","3 life-threatening now","Yes"',
            '"2026-11-28 18:10","Private message do not publish","EN","","","cold","heat","2","1","front","working","1 today","No"',
            '"2026-11-28 18:15","Допоможіть, будь ласка. Мама на інсуліні, остання ручка порожня, а аптека не працює і нової не дістати. 4 поверх, ліфт не працює, вона не може ходити сходами. Нас четверо, немовля мерзне.","UK","insulin:critical, baby under 1","","cold","heat, medication:critical","4","4","unknown","broken","3 life-threatening now","Yes"',
        ]
    )

    with tempfile.TemporaryDirectory(prefix="pigeon_set_b_test_") as tmp:
        td = Path(tmp)
        csv_file = td / "mock_forms.csv"
        out_jsonl = td / "venue_test.jsonl"
        adj_md = td / "ADJUDICATION.md"
        sha_file = td / "SET_B.sha256"
        csv_file.write_text(mock_csv, encoding="utf-8")

        summary = import_venue_csv(
            csv_path=csv_file,
            out_jsonl=out_jsonl,
            train_jsonl=None,
            adjudication_md=adj_md,
            freeze=True,
            sha256_path=sha_file,
        )

        # Row 1 & Row 2 accepted; Row 3 rejected (consent=No); Row 4 rejected (Olena stage quarantine leak)
        assert summary["total_csv_rows"] == 4, summary
        assert summary["accepted_rows"] == 2, summary
        assert summary["rejected_rows"] == 2, summary
        assert summary["frozen"] is True
        assert sha_file.exists()

        lines = [json.loads(l) for l in out_jsonl.read_text(encoding="utf-8").splitlines() if l.strip()]
        assert len(lines) == 2

        # Verify row 1: canonical 10-key order, urgency last, water="no", cold="yes", heat="yes", urgency=1
        r1 = lines[0]["label"]
        assert tuple(r1.keys()) == TOP_LEVEL_KEYS
        assert list(r1.keys())[-1] == "urgency"
        assert r1["people"] == 3
        assert r1["floor"] == 2
        assert r1["building_part"] == "rear"
        assert r1["lift"] == "broken"
        assert r1["hazards"] == {"cold": "yes"}
        assert r1["needs"] == {"heat": "yes", "water": "no"}
        assert r1["urgency"] == 1
        assert validate_schema(r1, require_key_order=True) == []
        assert validate_clinical_and_urgency(r1, message=lines[0]["message"]) == []

        # Verify row 2: >15 clamped to 15 + didnt_fit=True, basement=-1, critical water hazard -> urgency=3
        r2 = lines[1]["label"]
        assert tuple(r2.keys()) == TOP_LEVEL_KEYS
        assert r2["people"] == 15
        assert r2["floor"] == -1
        assert r2["didnt_fit"] is True
        assert r2["hazards"] == {"water": "critical"}
        assert r2["urgency"] == 3
        assert validate_schema(r2, require_key_order=True) == []

        # Verify SHA-256 file matches exact file digest
        expected_line = f"{compute_sha256(out_jsonl)}  {out_jsonl.name}"
        assert sha_file.read_text(encoding="utf-8").strip() == expected_line
        assert adj_md.exists() and "set_b_001" in adj_md.read_text(encoding="utf-8")

    print("import_venue_set_b.py self-test PASSED (parsing, canonical 10-key order, consent filter, leakage block, SHA-256 freeze).")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Import Google Forms CSV into canonical Set B venue_test.jsonl.")
    parser.add_argument("--csv", type=Path, default=None, help="Path to Google Forms CSV export")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_JSONL, help="Output canonical JSONL (default: venue/venue_test.jsonl)")
    parser.add_argument("--train-jsonl", type=Path, default=DEFAULT_TRAIN_JSONL, help="Training JSONL for leakage check")
    parser.add_argument("--adjudication-md", type=Path, default=DEFAULT_ADJUDICATION_MD, help="Blind adjudication markdown output")
    parser.add_argument("--freeze", action="store_true", help="Write venue/SET_B.sha256 after generating JSONL")
    parser.add_argument("--sha256-out", type=Path, default=DEFAULT_SHA256_PATH, help="SHA-256 output path when --freeze is set")
    parser.add_argument("--threshold", type=float, default=JACCARD_THRESHOLD, help="5-gram Jaccard leakage threshold")
    parser.add_argument("--self-test", action="store_true", help="Run built-in unit test on temporary mock CSV and exit")
    args = parser.parse_args(argv)

    if args.self_test:
        run_self_test()
        return 0

    if args.csv is None:
        parser.error("--csv is required unless --self-test is passed.")

    summary = import_venue_csv(
        csv_path=args.csv,
        out_jsonl=args.out,
        train_jsonl=args.train_jsonl,
        adjudication_md=args.adjudication_md,
        freeze=args.freeze,
        sha256_path=args.sha256_out,
        threshold=args.threshold,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    if args.adjudication_md and args.adjudication_md.exists():
        print("\n" + args.adjudication_md.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
