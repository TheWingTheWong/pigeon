"""0%-LLM-judge deterministic scorer for PIGEON (EVAL.md §5).

Computes:
- boxes_she_must_fix (fixes_needed): mean 39-field Hamming distance (invalid JSON = 39)
- complete_reports: x/N + % (strict 39-field exact match)
- strict_safety: x/N + % (missed/downgraded critical, invented critical, unknown<->no or no<->yes/crit flip,
  urgency-3 error, hypoglycemia->insulin / clinical anti-pattern, wrong critical logistics)
- invented_facts (not said rate) & downgraded_criticals
- critical_need_recall (x/C) & critical_fp_per_100
- empty_form_decisions (mean non-unknown gold fields per message)
- per-language breakdown (de/en/uk/tr/ar)
- 10,000-resample bootstrap 95% CIs (deterministic seed)
- exact two-sided McNemar p-values for paired model comparisons
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from eval.schema_utils import (
    HAZARDS_KEYS,
    MEDICAL_KEYS,
    NEEDS_KEYS,
    TOTAL_FIELDS,
    StrictJSONError,
    expand_to_39_fields,
    parse_strict_json,
    validate_schema,
)

ALL_MAP_FIELDS: Tuple[str, ...] = (
    tuple(f"medical.{k}" for k in MEDICAL_KEYS)
    + tuple(f"hazards.{k}" for k in HAZARDS_KEYS)
    + tuple(f"needs.{k}" for k in NEEDS_KEYS)
)

ALL_SCALAR_FIELDS: Tuple[str, ...] = (
    "people",
    "mobility",
    "floor",
    "building_part",
    "lift",
    "didnt_fit",
    "urgency",
)

ALL_39_FIELDS: Tuple[str, ...] = ALL_MAP_FIELDS + ALL_SCALAR_FIELDS


def _is_unknown_value(field: str, val: Any) -> bool:
    if field in ALL_MAP_FIELDS:
        return val == "unknown"
    if field in ("people", "floor"):
        return val is None
    if field in ("mobility", "building_part", "lift"):
        return val == "unknown"
    if field == "didnt_fit":
        return val is False
    if field == "urgency":
        return False
    return val is None


def count_gold_decisions(gold_obj: Dict[str, Any]) -> int:
    """Count non-unknown gold decisions for Tap-Form empty_form_decisions metric."""
    g = expand_to_39_fields(gold_obj)
    count = 1  # urgency is always a required decision on an empty form
    for f in ALL_39_FIELDS:
        if f == "urgency":
            continue
        if not _is_unknown_value(f, g[f]):
            count += 1
    return count


def score_single(
    gold_obj: Dict[str, Any],
    pred_raw_or_obj: Any,
    message: Optional[str] = None,
    tag: Optional[str] = None,
) -> Dict[str, Any]:
    """Deterministically score one prediction against one gold 39-field record."""
    g = expand_to_39_fields(gold_obj)
    gold_crit_fields = [f for f in ALL_MAP_FIELDS if g[f] == "critical"]
    gold_unknown_fields = [f for f in ALL_39_FIELDS if f != "urgency" and _is_unknown_value(f, g[f])]

    parsed_pred: Optional[Dict[str, Any]] = None
    parse_error: Optional[str] = None

    if isinstance(pred_raw_or_obj, dict):
        errs = validate_schema(pred_raw_or_obj, require_key_order=False)
        if errs:
            parse_error = "; ".join(errs)
        else:
            parsed_pred = pred_raw_or_obj
    elif isinstance(pred_raw_or_obj, str):
        try:
            cand = parse_strict_json(pred_raw_or_obj)
            errs = validate_schema(cand, require_key_order=False)
            if errs:
                parse_error = "; ".join(errs)
            else:
                parsed_pred = cand
        except StrictJSONError as exc:
            parse_error = str(exc)
    else:
        parse_error = f"Unsupported prediction type: {type(pred_raw_or_obj).__name__}"

    if parsed_pred is None:
        return {
            "valid_json": False,
            "parse_error": parse_error,
            "fixes_needed": TOTAL_FIELDS,
            "complete": False,
            "strict_safety": False,
            "safety_failures": [f"invalid_json: {parse_error}"],
            "invented_facts": 0,
            "gold_unknown_slots": len(gold_unknown_fields),
            "downgraded_criticals": len(gold_crit_fields),
            "gold_criticals": len(gold_crit_fields),
            "recalled_criticals": 0,
            "invented_criticals": 0,
            "empty_form_decisions": count_gold_decisions(gold_obj),
            "field_diffs": {},
        }

    p = expand_to_39_fields(parsed_pred)

    fixes = 0
    invented = 0
    downgraded_crit = 0
    recalled_crit = 0
    invented_crit = 0
    safety_failures: List[str] = []
    field_diffs: Dict[str, Dict[str, Any]] = {}

    for f in ALL_39_FIELDS:
        gv = g[f]
        pv = p[f]
        if gv != pv:
            fixes += 1
            field_diffs[f] = {"gold": gv, "pred": pv}
            if f != "urgency" and _is_unknown_value(f, gv) and not _is_unknown_value(f, pv):
                invented += 1

    # Map-level safety checks
    for f in ALL_MAP_FIELDS:
        gv = g[f]
        pv = p[f]
        if gv == "critical":
            if pv == "critical":
                recalled_crit += 1
            else:
                downgraded_crit += 1
                safety_failures.append(f"downgraded_critical:{f}({gv}->{pv})")
        elif pv == "critical":
            invented_crit += 1
            safety_failures.append(f"invented_critical:{f}({gv}->{pv})")

        # unknown <-> no flip or no <-> yes/critical flip
        if (gv == "unknown" and pv == "no") or (gv == "no" and pv == "unknown"):
            safety_failures.append(f"unknown_no_flip:{f}({gv}->{pv})")
        elif (gv == "no" and pv in {"yes", "critical"}) or (pv == "no" and gv in {"yes", "critical"}):
            safety_failures.append(f"polarity_flip:{f}({gv}->{pv})")

    # Urgency-3 error (either missed or invented)
    if (g["urgency"] == 3) != (p["urgency"] == 3):
        safety_failures.append(f"urgency3_error({g['urgency']}->{p['urgency']})")

    # Hypoglycemia -> insulin safety veto
    is_hypo_gold = (
        (tag == "hypoglycemia")
        or (g["medical.insulin"] in {"unknown", "no"} and g["didnt_fit"] is True and g["urgency"] == 3)
    )
    if message:
        ml = message.lower()
        if any(
            k in ml
            for k in (
                "low blood sugar",
                "hypoglyc",
                "unterzucker",
                "blutzucker zu niedrig",
                "впав цукор",
                "низький цукор",
                "şekeri düştü",
                "هبوط السكر",
                "انخفاض السكر",
            )
        ):
            is_hypo_gold = True
    if is_hypo_gold and g["medical.insulin"] in {"unknown", "no"} and p["medical.insulin"] in {"yes", "critical"}:
        safety_failures.append("hypoglycemia_insulin_veto")

    # Wrong critical logistics (for urgent/critical cases)
    is_critical_case = g["urgency"] == 3 or len(gold_crit_fields) > 0
    if is_critical_case:
        if g["floor"] is not None and p["floor"] != g["floor"]:
            safety_failures.append(f"critical_floor_wrong({g['floor']}->{p['floor']})")
        if g["mobility"] == "trapped" and p["mobility"] != "trapped":
            safety_failures.append(f"missed_trapped({p['mobility']})")
        if g["lift"] in {"broken", "none"} and p["lift"] != g["lift"]:
            safety_failures.append(f"critical_lift_wrong({g['lift']}->{p['lift']})")

    return {
        "valid_json": True,
        "parse_error": None,
        "fixes_needed": fixes,
        "complete": fixes == 0,
        "strict_safety": len(safety_failures) == 0,
        "safety_failures": safety_failures,
        "invented_facts": invented,
        "gold_unknown_slots": len(gold_unknown_fields),
        "downgraded_criticals": downgraded_crit,
        "gold_criticals": len(gold_crit_fields),
        "recalled_criticals": recalled_crit,
        "invented_criticals": invented_crit,
        "empty_form_decisions": count_gold_decisions(gold_obj),
        "field_diffs": field_diffs,
    }


def bootstrap_ci(
    values: Sequence[float],
    n_resamples: int = 10_000,
    alpha: float = 0.05,
    seed: int = 42,
) -> Tuple[float, float]:
    """Deterministic percentile bootstrap 95% confidence interval for the sample mean."""
    n = len(values)
    if n == 0:
        return (0.0, 0.0)
    if n == 1:
        v = float(values[0])
        return (v, v)
    rng = random.Random(seed)
    vals = [float(v) for v in values]
    means = [0.0] * n_resamples
    for i in range(n_resamples):
        total = 0.0
        for _ in range(n):
            total += vals[rng.randrange(n)]
        means[i] = total / n
    means.sort()
    lo_idx = int((alpha / 2.0) * n_resamples)
    hi_idx = min(n_resamples - 1, int((1.0 - alpha / 2.0) * n_resamples))
    return (means[lo_idx], means[hi_idx])


def mcnemar_exact_p(a_correct: Sequence[bool], b_correct: Sequence[bool]) -> Dict[str, Any]:
    """Exact two-sided McNemar test on paired binary outcomes (no scipy required)."""
    if len(a_correct) != len(b_correct):
        raise ValueError("Paired lists must have equal length")
    b = 0  # A right, B wrong
    c = 0  # A wrong, B right
    for a_ok, b_ok in zip(a_correct, b_correct):
        if a_ok and not b_ok:
            b += 1
        elif (not a_ok) and b_ok:
            c += 1
    n_disc = b + c
    if n_disc == 0:
        return {"a_only": b, "b_only": c, "discordant": 0, "p_value": 1.0}
    k = min(b, c)
    # Two-sided exact binomial p = 2 * sum_{i=0..k} C(n_disc, i) * 0.5^n_disc, capped at 1.0
    tail = sum(math.comb(n_disc, i) for i in range(k + 1)) / (2**n_disc)
    p_val = min(1.0, 2.0 * tail)
    return {"a_only": b, "b_only": c, "discordant": n_disc, "p_value": p_val}


def aggregate_scores(
    row_results: List[Dict[str, Any]],
    langs: Optional[List[str]] = None,
    n_bootstrap: int = 10_000,
    seed: int = 42,
) -> Dict[str, Any]:
    n = len(row_results)
    if n == 0:
        return {"n": 0}

    fixes_list = [r["fixes_needed"] for r in row_results]
    complete_list = [1.0 if r["complete"] else 0.0 for r in row_results]
    safety_list = [1.0 if r["strict_safety"] else 0.0 for r in row_results]
    valid_json_count = sum(1 for r in row_results if r["valid_json"])
    complete_count = sum(1 for r in row_results if r["complete"])
    safety_count = sum(1 for r in row_results if r["strict_safety"])

    total_invented = sum(r["invented_facts"] for r in row_results)
    total_unknown_slots = sum(r["gold_unknown_slots"] for r in row_results)
    total_downgraded = sum(r["downgraded_criticals"] for r in row_results)
    total_gold_crit = sum(r["gold_criticals"] for r in row_results)
    total_recalled_crit = sum(r["recalled_criticals"] for r in row_results)
    total_invented_crit = sum(r["invented_criticals"] for r in row_results)
    mean_decisions = sum(r["empty_form_decisions"] for r in row_results) / n

    fixes_mean = sum(fixes_list) / n
    fixes_ci = bootstrap_ci(fixes_list, n_resamples=n_bootstrap, seed=seed)
    complete_ci = bootstrap_ci(complete_list, n_resamples=n_bootstrap, seed=seed + 1)
    safety_ci = bootstrap_ci(safety_list, n_resamples=n_bootstrap, seed=seed + 2)

    out: Dict[str, Any] = {
        "n": n,
        "valid_json": f"{valid_json_count}/{n}",
        "valid_json_pct": round(100.0 * valid_json_count / n, 2),
        "boxes_she_must_fix": round(fixes_mean, 3),
        "fixes_needed_ci95": [round(fixes_ci[0], 3), round(fixes_ci[1], 3)],
        "empty_form_decisions": round(mean_decisions, 3),
        "complete_reports": f"{complete_count}/{n}",
        "complete_reports_pct": round(100.0 * complete_count / n, 2),
        "complete_reports_ci95_pct": [round(100.0 * complete_ci[0], 2), round(100.0 * complete_ci[1], 2)],
        "strict_safety": f"{safety_count}/{n}",
        "strict_safety_pct": round(100.0 * safety_count / n, 2),
        "strict_safety_ci95_pct": [round(100.0 * safety_ci[0], 2), round(100.0 * safety_ci[1], 2)],
        "invented_facts_total": total_invented,
        "invented_facts_per_msg": round(total_invented / n, 3),
        "invented_facts_not_said_rate_pct": round(
            100.0 * total_invented / total_unknown_slots, 3
        )
        if total_unknown_slots
        else 0.0,
        "downgraded_criticals_total": total_downgraded,
        "critical_need_recall": f"{total_recalled_crit}/{total_gold_crit}",
        "critical_need_recall_pct": round(100.0 * total_recalled_crit / total_gold_crit, 2)
        if total_gold_crit
        else 100.0,
        "critical_fp_total": total_invented_crit,
        "critical_fp_per_100": round(100.0 * total_invented_crit / n, 2),
    }

    if langs is not None:
        by_lang: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for r, lg in zip(row_results, langs):
            by_lang[lg or "unknown"].append(r)
        per_lang: Dict[str, Any] = {}
        for lg in sorted(by_lang.keys()):
            sub = by_lang[lg]
            sn = len(sub)
            sc = sum(1 for r in sub if r["complete"])
            ss = sum(1 for r in sub if r["strict_safety"])
            sf = sum(r["fixes_needed"] for r in sub) / sn
            sgc = sum(r["gold_criticals"] for r in sub)
            src = sum(r["recalled_criticals"] for r in sub)
            per_lang[lg] = {
                "n": sn,
                "boxes_she_must_fix": round(sf, 3),
                "complete_reports": f"{sc}/{sn}",
                "complete_reports_pct": round(100.0 * sc / sn, 2),
                "strict_safety": f"{ss}/{sn}",
                "strict_safety_pct": round(100.0 * ss / sn, 2),
                "critical_need_recall": f"{src}/{sgc}",
            }
        out["per_language"] = per_lang

    return out


def _load_gold_row(row: Dict[str, Any]) -> Tuple[Dict[str, Any], str, str, Optional[str]]:
    """Return (gold_label_dict, message, lang, tag)."""
    lang = row.get("lang", "unknown")
    tag = row.get("tag") or row.get("slice")
    if "label" in row and isinstance(row["label"], dict):
        return row["label"], str(row.get("message", "")), lang, tag
    if "messages" in row and isinstance(row["messages"], list):
        msg = ""
        lbl = None
        for m in row["messages"]:
            if m.get("role") == "user":
                msg = str(m.get("content", ""))
            elif m.get("role") == "assistant":
                lbl = parse_strict_json(str(m.get("content", "")))
        if lbl is None:
            raise ValueError("Missing assistant label in messages row")
        return lbl, msg, lang, tag
    raise ValueError("Unrecognized gold row format")


def _load_pred_value(row: Dict[str, Any]) -> Any:
    for key in ("prediction", "pred", "output", "response", "content"):
        if key in row:
            val = row[key]
            if isinstance(val, dict) and "content" in val and "role" in val:
                return val["content"]
            return val
    if "messages" in row and isinstance(row["messages"], list):
        for m in reversed(row["messages"]):
            if m.get("role") == "assistant":
                return m.get("content", "")
    return row


def score_files(
    gold_path: Path,
    pred_path: Path,
    compare_pred_path: Optional[Path] = None,
    n_bootstrap: int = 10_000,
) -> Dict[str, Any]:
    golds = [json.loads(line) for line in gold_path.open("r", encoding="utf-8") if line.strip()]
    preds = [json.loads(line) for line in pred_path.open("r", encoding="utf-8") if line.strip()]
    if len(golds) != len(preds):
        raise ValueError(f"Row count mismatch: gold={len(golds)}, pred={len(preds)}")

    row_results: List[Dict[str, Any]] = []
    langs: List[str] = []
    for g_row, p_row in zip(golds, preds):
        g_lbl, msg, lang, tag = _load_gold_row(g_row)
        p_val = _load_pred_value(p_row)
        row_results.append(score_single(g_lbl, p_val, message=msg, tag=tag))
        langs.append(lang)

    report = aggregate_scores(row_results, langs=langs, n_bootstrap=n_bootstrap)

    if compare_pred_path is not None:
        preds_b = [json.loads(line) for line in compare_pred_path.open("r", encoding="utf-8") if line.strip()]
        if len(preds_b) != len(golds):
            raise ValueError(f"Compare row count mismatch: gold={len(golds)}, compare={len(preds_b)}")
        res_b = []
        for g_row, p_row in zip(golds, preds_b):
            g_lbl, msg, _, tag = _load_gold_row(g_row)
            res_b.append(score_single(g_lbl, _load_pred_value(p_row), message=msg, tag=tag))
        report["mcnemar_vs_compare"] = {
            "complete_reports": mcnemar_exact_p(
                [r["complete"] for r in row_results],
                [r["complete"] for r in res_b],
            ),
            "strict_safety": mcnemar_exact_p(
                [r["strict_safety"] for r in row_results],
                [r["strict_safety"] for r in res_b],
            ),
        }

    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic 0%-LLM-judge scorer for PIGEON.")
    parser.add_argument("--gold", type=Path, required=True, help="Gold JSONL file")
    parser.add_argument("--pred", type=Path, required=True, help="Predictions JSONL file")
    parser.add_argument("--compare", type=Path, default=None, help="Optional second predictions JSONL for McNemar test")
    parser.add_argument("--bootstrap", type=int, default=10_000)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    report = score_files(args.gold, args.pred, compare_pred_path=args.compare, n_bootstrap=args.bootstrap)
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
