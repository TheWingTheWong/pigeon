"""Deterministic purification & audit filter for PIGEON training/synthetic JSONL data (EVAL.md §3-4).

Validates every row for:
1. Strict JSON (no duplicate keys, no <think> tags, no markdown fences)
2. Exact 10-key schema in causal order (urgency LAST) & sorted map sub-keys, no literal "unknown" in maps
3. Deterministic urgency table compliance
4. Clinical coupling & life-safety anti-pattern compliance
5. Zero quarantine / stage leakage
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from eval.check_leakage import (
    JACCARD_THRESHOLD,
    build_quarantine_corpus,
    char_ngrams,
    check_text_leakage,
    normalize_text,
)
from eval.schema_utils import (
    StrictJSONError,
    parse_strict_json,
    serialize_canonical_json,
    validate_clinical_and_urgency,
    validate_schema,
)


def extract_pair(row: Dict[str, Any]) -> Tuple[str, str, Optional[str]]:
    """Extract (user_message, raw_assistant_json, row_id) from either Distil two-turn or raw seed format."""
    row_id = row.get("id")
    if "messages" in row and isinstance(row["messages"], list):
        user_msg = ""
        asst_msg = ""
        for m in row["messages"]:
            if m.get("role") == "user":
                user_msg = str(m.get("content", ""))
            elif m.get("role") == "assistant":
                asst_msg = str(m.get("content", ""))
        return user_msg, asst_msg, row_id
    if "message" in row and "label" in row:
        label = row["label"]
        raw = label if isinstance(label, str) else json.dumps(label, ensure_ascii=False, separators=(",", ":"))
        return str(row["message"]), raw, row_id
    raise ValueError("Row must contain either 'messages' (Distil format) or 'message'+'label'")


def audit_row(
    row: Dict[str, Any],
    q_grams: Dict[str, set],
    q_norms: Dict[str, str],
    require_key_order: bool = True,
    canonicalize_output: bool = False,
) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    """Audit a single row. Returns (clean_row_or_None, error_reasons)."""
    reasons: List[str] = []
    try:
        user_msg, raw_asst, _ = extract_pair(row)
    except Exception as exc:
        return None, [f"Malformed row structure: {exc}"]

    if not user_msg.strip():
        reasons.append("Empty user message")

    # 1. Leakage check
    leak_reasons = check_text_leakage(user_msg, q_grams, q_norms, threshold=JACCARD_THRESHOLD)
    reasons.extend([f"LEAKAGE: {r}" for r in leak_reasons])

    # 2. Strict JSON parse
    try:
        parsed = parse_strict_json(raw_asst)
    except StrictJSONError as exc:
        reasons.append(f"JSON: {exc}")
        return None, reasons

    # 3. Schema check
    schema_errs = validate_schema(parsed, require_key_order=require_key_order and not canonicalize_output)
    reasons.extend([f"SCHEMA: {e}" for e in schema_errs])
    if schema_errs:
        return None, reasons

    # 4. Clinical & urgency check
    clin_errs = validate_clinical_and_urgency(parsed, message=user_msg)
    reasons.extend([f"CLINICAL: {e}" for e in clin_errs])

    if reasons:
        return None, reasons

    if canonicalize_output and "messages" in row:
        clean_row = {
            "messages": [
                {"role": "user", "content": user_msg},
                {"role": "assistant", "content": serialize_canonical_json(parsed)},
            ]
        }
        return clean_row, []
    return row, []


def audit_file(
    input_path: Path,
    output_clean: Optional[Path] = None,
    output_rejected: Optional[Path] = None,
    extra_quarantine: Optional[Path] = None,
    require_key_order: bool = True,
    canonicalize_output: bool = False,
) -> Dict[str, Any]:
    is_suite_d = input_path.resolve() == (Path(__file__).resolve().parent / "suite_d_sealed.jsonl").resolve()
    corpus = build_quarantine_corpus(extra_quarantine, include_suite_d=not is_suite_d)
    q_norms = {k: normalize_text(v) for k, v in corpus.items()}
    q_grams = {k: char_ngrams(v, 5) for k, v in corpus.items()}

    total = 0
    kept = 0
    rejected = 0
    reason_counts: Counter = Counter()
    clean_rows: List[Dict[str, Any]] = []
    rejected_rows: List[Dict[str, Any]] = []

    with input_path.open("r", encoding="utf-8") as fh:
        for idx, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            total += 1
            try:
                row = json.loads(line)
            except Exception as exc:
                rejected += 1
                reason_counts["JSONL_PARSE_ERROR"] += 1
                rejected_rows.append({"line": idx, "reasons": [f"JSONL parse error: {exc}"]})
                continue

            clean_row, errs = audit_row(
                row,
                q_grams=q_grams,
                q_norms=q_norms,
                require_key_order=require_key_order,
                canonicalize_output=canonicalize_output,
            )
            if errs:
                rejected += 1
                for e in errs:
                    reason_counts[e.split(":")[0]] += 1
                rejected_rows.append({"line": idx, "id": row.get("id", f"line_{idx}"), "reasons": errs, "row": row})
            else:
                kept += 1
                assert clean_row is not None
                clean_rows.append(clean_row)

    if output_clean is not None:
        output_clean.parent.mkdir(parents=True, exist_ok=True)
        with output_clean.open("w", encoding="utf-8") as fh:
            for r in clean_rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    if output_rejected is not None:
        output_rejected.parent.mkdir(parents=True, exist_ok=True)
        with output_rejected.open("w", encoding="utf-8") as fh:
            for r in rejected_rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    return {
        "input": str(input_path),
        "total": total,
        "kept": kept,
        "rejected": rejected,
        "keep_rate": (kept / total) if total else 0.0,
        "reason_counts": dict(reason_counts),
        "rejected_sample": rejected_rows[:20],
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic audit & purification filter for PIGEON JSONL.")
    parser.add_argument("input_jsonl", type=Path)
    parser.add_argument("--out-clean", type=Path, default=None, help="Write purified clean rows here")
    parser.add_argument("--out-rejected", type=Path, default=None, help="Write rejected rows + reasons here")
    parser.add_argument("--extra-quarantine", type=Path, default=None)
    parser.add_argument("--canonicalize", action="store_true", help="Rewrite valid assistant JSON in canonical 10-key order")
    parser.add_argument("--relax-order", action="store_true", help="Do not fail solely on JSON key ordering")
    args = parser.parse_args(argv)

    summary = audit_file(
        args.input_jsonl,
        output_clean=args.out_clean,
        output_rejected=args.out_rejected,
        extra_quarantine=args.extra_quarantine,
        require_key_order=not args.relax_order,
        canonicalize_output=args.canonicalize,
    )
    print(
        f"Audited {summary['total']} rows from {args.input_jsonl}: "
        f"{summary['kept']} kept ({summary['keep_rate']*100:.1f}%), {summary['rejected']} rejected."
    )
    if summary["reason_counts"]:
        print("Rejection categories:", json.dumps(summary["reason_counts"]))
    for item in summary["rejected_sample"]:
        print(f"  [REJECT] line {item['line']} ({item.get('id', '')}): {'; '.join(item['reasons'])}")
    return 1 if summary["rejected"] > 0 and args.out_clean is None else 0


if __name__ == "__main__":
    sys.exit(main())
