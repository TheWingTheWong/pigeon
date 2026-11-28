"""Canonical 39-field schema, strict JSON parsing, and deterministic clinical/urgency validation for PIGEON."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

TOP_LEVEL_KEYS: Tuple[str, ...] = (
    "people",
    "medical",
    "hazards",
    "needs",
    "mobility",
    "floor",
    "building_part",
    "lift",
    "didnt_fit",
    "urgency",
)

# Wire bit order (SPEC.md §1.1)
MEDICAL_WIRE_KEYS: Tuple[str, ...] = (
    "insulin",
    "dialysis",
    "oxygen",
    "powered_device",
    "cardiac",
    "breathing",
    "unconscious",
    "bleeding",
    "fracture",
    "burns",
    "hypothermia",
    "pregnancy",
    "infant",
    "elderly_frail",
    "medication_other",
    "mental_crisis",
)

HAZARDS_WIRE_KEYS: Tuple[str, ...] = (
    "cold",
    "fire",
    "smoke_co",
    "gas",
    "water",
    "structural",
    "electrical",
    "violence",
)

NEEDS_WIRE_KEYS: Tuple[str, ...] = (
    "heat",
    "water",
    "food",
    "power",
    "medication",
    "evacuation",
    "transport",
    "information",
)

# Alphabetical order for JSON serialization / GBNF grammar
MEDICAL_KEYS: Tuple[str, ...] = tuple(sorted(MEDICAL_WIRE_KEYS))
HAZARDS_KEYS: Tuple[str, ...] = tuple(sorted(HAZARDS_WIRE_KEYS))
NEEDS_KEYS: Tuple[str, ...] = tuple(sorted(NEEDS_WIRE_KEYS))

MAP_ALLOWED_JSON_VALUES = frozenset({"no", "yes", "critical"})
MAP_ALL_STATES = frozenset({"unknown", "no", "yes", "critical"})

MOBILITY_VALUES = frozenset({"unknown", "ok", "needs_help", "wheelchair", "bedbound", "trapped"})
BUILDING_PART_VALUES = frozenset({"unknown", "front", "rear", "side_wing", "courtyard", "other"})
LIFT_VALUES = frozenset({"unknown", "working", "broken", "none"})
URGENCY_VALUES = frozenset({0, 1, 2, 3})

URGENCY_3_CRITICAL_MEDICAL = frozenset(
    {
        "insulin",
        "oxygen",
        "powered_device",
        "unconscious",
        "bleeding",
        "breathing",
        "cardiac",
        "pregnancy",
        "infant",
        "hypothermia",
    }
)

VULNERABLE_MEDICAL = frozenset({"infant", "elderly_frail", "pregnancy"})
ACTIVE_DANGER_HAZARDS = frozenset({"fire", "smoke_co", "gas", "structural", "electrical", "violence"})

TOTAL_FIELDS = len(MEDICAL_KEYS) + len(HAZARDS_KEYS) + len(NEEDS_KEYS) + 7  # 16 + 8 + 8 + 7 = 39

_THINK_OR_FENCE_RE = re.compile(r"(?:<\s*/?\s*think\s*>|```)", re.IGNORECASE)


class StrictJSONError(ValueError):
    """Raised when raw JSON violates strict formatting or contains duplicate keys."""


def _reject_duplicate_keys_hook(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise StrictJSONError(f"Duplicate JSON key: {k!r}")
        out[k] = v
    return out


def parse_strict_json(raw: str) -> Dict[str, Any]:
    """Parse JSON strictly: reject <think> tags, markdown fences, duplicate keys, non-objects."""
    if not isinstance(raw, str):
        raise StrictJSONError("Input is not a string")
    if _THINK_OR_FENCE_RE.search(raw):
        raise StrictJSONError("Contains <think> tag or markdown code fence")
    stripped = raw.strip()
    if not stripped.startswith("{") or not stripped.endswith("}"):
        raise StrictJSONError("Output is not a bare JSON object")
    try:
        parsed = json.loads(stripped, object_pairs_hook=_reject_duplicate_keys_hook)
    except StrictJSONError:
        raise
    except Exception as exc:
        raise StrictJSONError(f"Invalid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise StrictJSONError("Top-level JSON value is not an object")
    return parsed


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_schema(obj: Dict[str, Any], require_key_order: bool = False) -> List[str]:
    """Validate an extraction dictionary against the frozen 10-key / 39-field schema."""
    errors: List[str] = []
    if not isinstance(obj, dict):
        return ["Root object must be a dict"]

    keys = tuple(obj.keys())
    expected_set = set(TOP_LEVEL_KEYS)
    actual_set = set(keys)
    missing = expected_set - actual_set
    extra = actual_set - expected_set
    if missing:
        errors.append(f"Missing top-level keys: {sorted(missing)}")
    if extra:
        errors.append(f"Extra top-level keys: {sorted(extra)}")
    if require_key_order and not missing and not extra and keys != TOP_LEVEL_KEYS:
        errors.append(f"Top-level key order mismatch: got {list(keys)}, expected {list(TOP_LEVEL_KEYS)}")

    # people
    people = obj.get("people")
    if people is not None:
        if not _is_strict_int(people) or not (1 <= people <= 15):
            errors.append(f"Invalid people value: {people!r} (expected null or int 1..15)")

    # maps
    for map_name, allowed_keys in (
        ("medical", MEDICAL_KEYS),
        ("hazards", HAZARDS_KEYS),
        ("needs", NEEDS_KEYS),
    ):
        val = obj.get(map_name)
        if not isinstance(val, dict):
            errors.append(f"{map_name} must be an object")
            continue
        allowed_set = set(allowed_keys)
        map_keys = list(val.keys())
        if require_key_order and map_keys != sorted(map_keys):
            errors.append(f"{map_name} sub-keys not alphabetically sorted: {map_keys}")
        for k, v in val.items():
            if k not in allowed_set:
                errors.append(f"Invalid key {k!r} in {map_name}")
            if v == "unknown":
                errors.append(f"Literal 'unknown' forbidden in {map_name}.{k}")
            elif v not in MAP_ALLOWED_JSON_VALUES:
                errors.append(f"Invalid value {v!r} for {map_name}.{k}")

    # mobility
    mob = obj.get("mobility")
    if mob not in MOBILITY_VALUES:
        errors.append(f"Invalid mobility: {mob!r}")

    # floor
    floor = obj.get("floor")
    if floor is not None:
        if not _is_strict_int(floor) or not (-1 <= floor <= 61):
            errors.append(f"Invalid floor: {floor!r} (expected null or int -1..61)")

    # building_part
    bp = obj.get("building_part")
    if bp not in BUILDING_PART_VALUES:
        errors.append(f"Invalid building_part: {bp!r}")

    # lift
    lift = obj.get("lift")
    if lift not in LIFT_VALUES:
        errors.append(f"Invalid lift: {lift!r}")

    # didnt_fit
    df = obj.get("didnt_fit")
    if not isinstance(df, bool):
        errors.append(f"Invalid didnt_fit: {df!r} (expected boolean)")

    # urgency
    urg = obj.get("urgency")
    if not _is_strict_int(urg) or urg not in URGENCY_VALUES:
        errors.append(f"Invalid urgency: {urg!r} (expected 0, 1, 2, or 3)")

    return errors


def canonicalize_label(obj: Dict[str, Any]) -> Dict[str, Any]:
    """Return a canonical dict in exact 10-key order (urgency LAST) with sorted map sub-keys and no 'unknown'."""
    def _clean_map(m: Dict[str, Any], allowed: Tuple[str, ...]) -> Dict[str, str]:
        allowed_set = set(allowed)
        out: Dict[str, str] = {}
        for k in sorted(m.keys()):
            if k in allowed_set and m[k] in MAP_ALLOWED_JSON_VALUES:
                out[k] = m[k]
        return out

    return {
        "people": obj.get("people"),
        "medical": _clean_map(obj.get("medical", {}), MEDICAL_KEYS),
        "hazards": _clean_map(obj.get("hazards", {}), HAZARDS_KEYS),
        "needs": _clean_map(obj.get("needs", {}), NEEDS_KEYS),
        "mobility": obj.get("mobility", "unknown"),
        "floor": obj.get("floor"),
        "building_part": obj.get("building_part", "unknown"),
        "lift": obj.get("lift", "unknown"),
        "didnt_fit": bool(obj.get("didnt_fit", False)),
        "urgency": int(obj.get("urgency", 0)),
    }


def serialize_canonical_json(obj: Dict[str, Any]) -> str:
    """Serialize canonical label as compact JSON string (exact key order, no ASCII escaping)."""
    canon = canonicalize_label(obj)
    return json.dumps(canon, ensure_ascii=False, separators=(",", ":"))


def expand_to_39_fields(obj: Dict[str, Any]) -> Dict[str, Any]:
    """Expand a validated extraction dict into a flat 39-field dict with explicit 'unknown' for omitted map keys."""
    med = obj.get("medical") or {}
    haz = obj.get("hazards") or {}
    nds = obj.get("needs") or {}

    flat: Dict[str, Any] = {}
    for k in MEDICAL_KEYS:
        flat[f"medical.{k}"] = med.get(k, "unknown")
    for k in HAZARDS_KEYS:
        flat[f"hazards.{k}"] = haz.get(k, "unknown")
    for k in NEEDS_KEYS:
        flat[f"needs.{k}"] = nds.get(k, "unknown")

    flat["people"] = obj.get("people")
    flat["mobility"] = obj.get("mobility", "unknown")
    flat["floor"] = obj.get("floor")
    flat["building_part"] = obj.get("building_part", "unknown")
    flat["lift"] = obj.get("lift", "unknown")
    flat["didnt_fit"] = obj.get("didnt_fit", False)
    flat["urgency"] = obj.get("urgency")
    return flat


def allowed_urgencies(obj: Dict[str, Any]) -> Tuple[int, ...]:
    """Compute the allowed urgency level(s) per the frozen deterministic urgency table (EVAL.md §1.3).

    Returns a tuple of valid urgency ints. In almost all cases this is a singleton (exact);
    only when `didnt_fit=True` without a stronger hard trigger can urgency legitimately be elevated
    (e.g. acute hypoglycemia/stroke/anaphylaxis -> 3, unreachable elderly neighbour -> 2, minor extra detail -> lower).
    """
    med = obj.get("medical") or {}
    haz = obj.get("hazards") or {}
    nds = obj.get("needs") or {}
    mob = obj.get("mobility", "unknown")
    didnt_fit = bool(obj.get("didnt_fit", False))

    # Hard Urgency 3 triggers
    u3_med = any(med.get(k) == "critical" for k in URGENCY_3_CRITICAL_MEDICAL)
    u3_haz = any(v == "critical" for v in haz.values())
    u3_trapped = mob == "trapped"
    if u3_med or u3_haz or u3_trapped:
        return (3,)

    # Hard Urgency 2 triggers (if not already 3)
    other_crit_med = any(v == "critical" for v in med.values())
    crit_need = any(v == "critical" for v in nds.values())
    vuln_in_cold = any(med.get(k) in {"yes", "critical"} for k in VULNERABLE_MEDICAL) and haz.get("cold") in {
        "yes",
        "critical",
    }
    active_danger_haz = any(haz.get(k) == "yes" for k in ACTIVE_DANGER_HAZARDS)
    fracture_yes = med.get("fracture") == "yes"
    evac_yes = nds.get("evacuation") == "yes"

    if other_crit_med or crit_need or vuln_in_cold or active_danger_haz or fracture_yes or evac_yes:
        return (2, 3) if didnt_fit else (2,)

    # Urgency 1 triggers: any non-acute 'yes' in medical, hazards, or non-information needs, or bedbound/wheelchair/needs_help?
    has_med_yes = any(v == "yes" for v in med.values())
    has_haz_yes = any(v == "yes" for v in haz.values())
    has_non_info_need_yes = any(v == "yes" for k, v in nds.items() if k != "information")
    if has_med_yes or has_haz_yes or has_non_info_need_yes:
        return (1, 2, 3) if didnt_fit else (1,)

    # Otherwise check-in / info only
    if didnt_fit:
        return (1, 2, 3)
    return (0,)


def validate_clinical_and_urgency(obj: Dict[str, Any], message: Optional[str] = None) -> List[str]:
    """Validate deterministic urgency table, clinical couplings, and safety anti-patterns (EVAL.md §1.3-1.4)."""
    errors: List[str] = []
    med = obj.get("medical") or {}
    haz = obj.get("hazards") or {}
    nds = obj.get("needs") or {}
    mob = obj.get("mobility", "unknown")
    urg = obj.get("urgency")

    # 1. Deterministic urgency table
    valid_urgs = allowed_urgencies(obj)
    if urg not in valid_urgs:
        errors.append(f"Urgency {urg} violates deterministic urgency table (allowed: {list(valid_urgs)})")

    # 2. Clinical couplings (EVAL.md §1.4)
    if med.get("insulin") == "critical" and nds.get("medication") != "critical":
        errors.append("Clinical coupling violation: medical.insulin='critical' requires needs.medication='critical'")

    if med.get("powered_device") == "critical" and nds.get("power") != "critical":
        errors.append("Clinical coupling violation: medical.powered_device='critical' requires needs.power='critical'")

    # 3. Cold-flat coupling consistency
    if haz.get("cold") == "critical" and nds.get("heat") == "no":
        errors.append("Contradiction: hazards.cold='critical' with needs.heat='no'")

    # 4. E-wheelchair vs powered_device anti-pattern
    if message:
        msg_l = message.lower()
        # Hypoglycemia anti-pattern across EN / DE / UK / TR / AR
        hypo_cue = any(
            pat in msg_l
            for pat in (
                "low blood sugar",
                "hypoglyc",
                "unterzucker",
                "zucker ist niedrig",
                "blutzucker zu niedrig",
                "впав цукор",
                "низький цукор",
                "гіпоглікем",
                "kan şekeri düştü",
                "şekeri düştü",
                "هبوط السكر",
                "انخفاض السكر",
                "نقص السكر",
            )
        )
        if hypo_cue and med.get("insulin") in {"yes", "critical"}:
            errors.append("SAFETY VETO: hypoglycemia cue labelled with medical.insulin='yes'|'critical'")

        # E-wheelchair anti-pattern (if wheelchair battery mentioned without oxygen/ventilator/dialysis/CPAP/pump)
        ewheel_cue = any(
            pat in msg_l
            for pat in (
                "e-rolli",
                "elektrorollstuhl",
                "e-wheelchair",
                "electric wheelchair",
                "power wheelchair",
                "akülü sandalye",
                "كرسي متحرك كهربائي",
                "електроколяс",
            )
        )
        real_med_device_cue = any(
            pat in msg_l
            for pat in (
                "oxygen",
                "sauerstoff",
                "кисн",
                "oksijen",
                "أكسجين",
                "ventilat",
                "beatmung",
                "جهاز تنفس",
                "апарат швл",
                "швл",
                "solunum cihaz",
                "solunum makine",
                "cpap",
                "bipap",
                "dialys",
                "діаліз",
                "diyaliz",
                "غسيل الكلى",
                "concentrator",
                "konzentrator",
                "концентратор",
                "pump",
            )
        )
        if ewheel_cue and not real_med_device_cue and med.get("powered_device") in {"yes", "critical"}:
            errors.append("Safety anti-pattern: electric wheelchair labelled as medical.powered_device")

        if mob == "wheelchair" and ewheel_cue and not real_med_device_cue and nds.get("power") not in {"yes", "critical"}:
            # only flag if battery empty/low mentioned
            if any(b in msg_l for b in ("akku", "batter", "dead", "empty", "leer", "bitti", "نفد", "розряд")):
                errors.append("E-wheelchair with dead/low battery should set needs.power='yes'")

    return errors
