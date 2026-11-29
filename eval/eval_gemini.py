"""Evaluate any PIGEON JSONL dataset against live-pinned Google Gemini via google-genai (Scoreboard Row 7).

Startup-verifies GEMINI_MODEL against client.models.list() and strictly forbids gemini-2.5-flash (SPEC.md §4).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.score import _load_gold_row, _load_pred_value, aggregate_scores, mcnemar_exact_p, score_single

DEFAULT_JOB_DESC = REPO_ROOT / "distil" / "ds1" / "job_description.json"
FORBIDDEN_MODELS = frozenset({"gemini-2.5-flash", "models/gemini-2.5-flash"})


def _percentile(sorted_vals: List[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((p / 100.0) * (len(sorted_vals) - 1)))))
    return round(sorted_vals[idx], 1)


def resolve_verified_gemini_model(client: Any, requested: Optional[str] = None) -> str:
    """Verify GEMINI_MODEL against client.models.list() and block forbidden legacy models."""
    available: List[str] = []
    for m in client.models.list():
        name = getattr(m, "name", "")
        if name:
            available.append(name)
            if name.startswith("models/"):
                available.append(name.split("/", 1)[1])

    target = requested or os.environ.get("GEMINI_MODEL")
    if target:
        if target in FORBIDDEN_MODELS:
            raise ValueError(f"Forbidden legacy model {target!r}; choose a current Gemini model from models.list().")
        if target not in available and f"models/{target}" not in available:
            raise ValueError(f"Requested GEMINI_MODEL {target!r} not found in client.models.list().")
        return target

    # Auto-pick newest non-forbidden flash model from live list
    preferred_prefixes = ("gemini-3.", "gemini-3-", "gemini-2.5-pro")
    for pref in preferred_prefixes:
        for name in available:
            short = name.split("/", 1)[1] if name.startswith("models/") else name
            if short.startswith(pref) and short not in FORBIDDEN_MODELS and "flash" in short:
                return short
    raise RuntimeError("No suitable non-forbidden GEMINI_MODEL found; set GEMINI_MODEL explicitly.")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate live-pinned Gemini model on PIGEON JSONL.")
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--model", type=str, default=None, help="Gemini model ID (or GEMINI_MODEL env var)")
    parser.add_argument("--job-description", type=Path, default=DEFAULT_JOB_DESC)
    parser.add_argument("--schema", type=Path, default=None, help="Optional JSON schema for response_json_schema")
    parser.add_argument("--compare", type=Path, default=None, help="Optional paired predictions JSONL for McNemar test")
    parser.add_argument("--out-preds", type=Path, default=None)
    parser.add_argument("--out-report", type=Path, default=None)
    parser.add_argument("--bootstrap", type=int, default=10_000)
    parser.add_argument("--workers", type=int, default=8, help="Concurrent Gemini requests")
    args = parser.parse_args(argv)

    from concurrent.futures import ThreadPoolExecutor
    from google import genai
    from google.genai import types

    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("Set GEMINI_API_KEY (or GOOGLE_API_KEY) before running eval_gemini.py")

    client = genai.Client(api_key=api_key)
    model_id = resolve_verified_gemini_model(client, requested=args.model)

    rows = [json.loads(l) for l in args.gold.open("r", encoding="utf-8") if l.strip()]
    system_prompt = json.loads(args.job_description.read_text(encoding="utf-8"))["task_description"]
    json_schema = json.loads(args.schema.read_text(encoding="utf-8")) if args.schema else None

    def _eval_one(item):
        idx, row = item
        gold_lbl, msg, lang, tag = _load_gold_row(row)
        t0 = time.perf_counter()
        content = ""
        usage_dict: Dict[str, Optional[int]] = {
            "prompt_tokens": None,
            "candidates_tokens": None,
            "thoughts_tokens": None,
            "total_tokens": None,
        }
        cfg_kwargs: Dict[str, Any] = {
            "system_instruction": system_prompt,
            "temperature": 0.0,
            "response_mime_type": "application/json",
        }
        if json_schema is not None:
            cfg_kwargs["response_json_schema"] = json_schema
        gen_cfg = types.GenerateContentConfig(**cfg_kwargs)

        max_attempts = 6
        for attempt in range(max_attempts):
            try:
                resp = client.models.generate_content(
                    model=model_id,
                    contents=msg,
                    config=gen_cfg,
                )
                content = (resp.text or "").strip()
                um = getattr(resp, "usage_metadata", None)
                if um is not None:
                    usage_dict = {
                        "prompt_tokens": getattr(um, "prompt_token_count", None),
                        "candidates_tokens": getattr(um, "candidates_token_count", None),
                        "thoughts_tokens": getattr(um, "thoughts_token_count", None),
                        "total_tokens": getattr(um, "total_token_count", None),
                    }
                break
            except Exception as exc:
                if attempt == max_attempts - 1:
                    content = f"ERROR: {exc}"
                else:
                    time.sleep(min(30.0, (2.0 ** attempt) + 0.5))
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        sc = score_single(gold_lbl, content, message=msg, tag=tag)
        pred_rec = {
            "id": row.get("id", f"row_{idx}"),
            "lang": lang,
            "model": model_id,
            "latency_ms": elapsed_ms,
            "usage": usage_dict,
            "prediction": content,
            "fixes_needed": sc["fixes_needed"],
            "complete": sc["complete"],
            "strict_safety": sc["strict_safety"],
            "safety_failures": sc["safety_failures"],
        }
        return elapsed_ms, sc, lang, pred_rec, usage_dict

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        results = list(pool.map(_eval_one, enumerate(rows)))

    latencies = [r[0] for r in results]
    scored = [r[1] for r in results]
    langs = [r[2] for r in results]
    preds = [r[3] for r in results]
    usages = [r[4] for r in results]

    if args.out_preds:
        args.out_preds.parent.mkdir(parents=True, exist_ok=True)
        with args.out_preds.open("w", encoding="utf-8") as fh:
            for p in preds:
                fh.write(json.dumps(p, ensure_ascii=False) + "\n")

    lat_sorted = sorted(latencies)
    report = aggregate_scores(scored, langs=langs, n_bootstrap=args.bootstrap)
    report["model"] = model_id
    report["schema_constrained"] = json_schema is not None
    report["latency_ms"] = {
        "p50": _percentile(lat_sorted, 50),
        "p95": _percentile(lat_sorted, 95),
        "mean": round(sum(latencies) / len(latencies), 1) if latencies else 0.0,
        "max": round(max(latencies), 1) if latencies else 0.0,
    }
    token_summary: Dict[str, Any] = {}
    for k in ("prompt_tokens", "candidates_tokens", "thoughts_tokens", "total_tokens"):
        vals = [u[k] for u in usages if isinstance(u.get(k), int)]
        token_summary[k] = {
            "count": len(vals),
            "total": sum(vals),
            "mean": round(sum(vals) / len(vals), 1) if vals else 0.0,
        }
    report["tokens"] = token_summary

    if args.compare is not None:
        preds_b = [json.loads(l) for l in args.compare.open("r", encoding="utf-8") if l.strip()]
        if len(preds_b) != len(rows):
            raise ValueError(f"Compare row count mismatch: gold={len(rows)}, compare={len(preds_b)}")
        res_b = []
        for g_row, p_row in zip(rows, preds_b):
            g_lbl, msg, _, tag = _load_gold_row(g_row)
            res_b.append(score_single(g_lbl, _load_pred_value(p_row), message=msg, tag=tag))
        report["compare_path"] = str(args.compare)
        report["mcnemar_vs_compare"] = {
            "complete_reports": mcnemar_exact_p(
                [r["complete"] for r in scored],
                [r["complete"] for r in res_b],
            ),
            "strict_safety": mcnemar_exact_p(
                [r["strict_safety"] for r in scored],
                [r["strict_safety"] for r in res_b],
            ),
        }

    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out_report:
        args.out_report.parent.mkdir(parents=True, exist_ok=True)
        args.out_report.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
