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

from eval.score import _load_gold_row, aggregate_scores, score_single

DEFAULT_JOB_DESC = REPO_ROOT / "distil" / "ds1" / "job_description.json"
FORBIDDEN_MODELS = frozenset({"gemini-2.5-flash", "models/gemini-2.5-flash"})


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

    def _eval_one(item):
        idx, row = item
        gold_lbl, msg, lang, tag = _load_gold_row(row)
        t0 = time.perf_counter()
        content = ""
        for attempt in range(3):
            try:
                resp = client.models.generate_content(
                    model=model_id,
                    contents=msg,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        temperature=0.0,
                        response_mime_type="application/json",
                    ),
                )
                content = (resp.text or "").strip()
                break
            except Exception as exc:
                if attempt == 2:
                    content = f"ERROR: {exc}"
                else:
                    time.sleep(1.5 * (attempt + 1))
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        sc = score_single(gold_lbl, content, message=msg, tag=tag)
        pred_rec = {
            "id": row.get("id", f"row_{idx}"),
            "lang": lang,
            "model": model_id,
            "latency_ms": elapsed_ms,
            "prediction": content,
            "fixes_needed": sc["fixes_needed"],
            "complete": sc["complete"],
            "strict_safety": sc["strict_safety"],
        }
        return elapsed_ms, sc, lang, pred_rec

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        results = list(pool.map(_eval_one, enumerate(rows)))

    latencies = [r[0] for r in results]
    scored = [r[1] for r in results]
    langs = [r[2] for r in results]
    preds = [r[3] for r in results]

    if args.out_preds:
        args.out_preds.parent.mkdir(parents=True, exist_ok=True)
        with args.out_preds.open("w", encoding="utf-8") as fh:
            for p in preds:
                fh.write(json.dumps(p, ensure_ascii=False) + "\n")

    lat_sorted = sorted(latencies)
    report = aggregate_scores(scored, langs=langs, n_bootstrap=args.bootstrap)
    report["model"] = model_id
    report["latency_ms"] = {
        "p50": lat_sorted[len(lat_sorted) // 2] if lat_sorted else 0.0,
        "p95": lat_sorted[min(len(lat_sorted) - 1, int(0.95 * len(lat_sorted)))] if lat_sorted else 0.0,
        "mean": round(sum(latencies) / len(latencies), 1) if latencies else 0.0,
    }

    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out_report:
        args.out_report.parent.mkdir(parents=True, exist_ok=True)
        args.out_report.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
