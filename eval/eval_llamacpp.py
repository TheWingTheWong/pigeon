"""Evaluate any JSONL dataset against a running llama-server in free JSON and/or json_schema mode.

Logs exact per-row predictions, p50/p95 latency (ms), and deterministic eval/score.py metrics
for Scoreboard Rows 3a, 3b, 4a, 4b, and 5 (EVAL.md §5).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.score import _load_gold_row, aggregate_scores, score_single

DEFAULT_JOB_DESC = REPO_ROOT / "distil" / "ds1" / "job_description.json"
DEFAULT_SCHEMA = REPO_ROOT / "codec" / "extraction.schema.json"


def _percentile(sorted_vals: List[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((p / 100.0) * (len(sorted_vals) - 1)))))
    return round(sorted_vals[idx], 1)


def query_llama_server(
    url: str,
    system_prompt: str,
    user_message: str,
    json_schema: Optional[Dict[str, Any]] = None,
    max_tokens: int = 512,
    timeout_s: float = 90.0,
) -> Dict[str, Any]:
    endpoint = url.rstrip("/") + "/v1/chat/completions"
    payload: Dict[str, Any] = {
        "model": "local",
        "temperature": 0.0,
        "max_tokens": max_tokens,
        "chat_template_kwargs": {"enable_thinking": False},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
    }
    if json_schema is not None:
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "pigeon_extraction", "strict": True, "schema": json_schema},
        }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    content = body["choices"][0]["message"]["content"]
    return {"content": content, "latency_ms": elapsed_ms}


def run_mode(
    rows: List[Dict[str, Any]],
    url: str,
    system_prompt: str,
    mode: str,
    json_schema: Optional[Dict[str, Any]],
    out_preds: Optional[Path] = None,
    n_bootstrap: int = 10_000,
) -> Dict[str, Any]:
    latencies: List[float] = []
    scored: List[Dict[str, Any]] = []
    langs: List[str] = []
    pred_records: List[Dict[str, Any]] = []

    use_schema = json_schema if mode == "json_schema" else None
    for idx, row in enumerate(rows):
        gold_lbl, msg, lang, tag = _load_gold_row(row)
        resp = query_llama_server(url, system_prompt, msg, json_schema=use_schema)
        latencies.append(resp["latency_ms"])
        sc = score_single(gold_lbl, resp["content"], message=msg, tag=tag)
        scored.append(sc)
        langs.append(lang)
        pred_records.append(
            {
                "id": row.get("id", f"row_{idx}"),
                "lang": lang,
                "mode": mode,
                "latency_ms": resp["latency_ms"],
                "prediction": resp["content"],
                "fixes_needed": sc["fixes_needed"],
                "complete": sc["complete"],
                "strict_safety": sc["strict_safety"],
                "safety_failures": sc["safety_failures"],
            }
        )

    if out_preds is not None:
        out_preds.parent.mkdir(parents=True, exist_ok=True)
        with out_preds.open("w", encoding="utf-8") as fh:
            for rec in pred_records:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    lat_sorted = sorted(latencies)
    summary = aggregate_scores(scored, langs=langs, n_bootstrap=n_bootstrap)
    summary["mode"] = mode
    summary["latency_ms"] = {
        "p50": _percentile(lat_sorted, 50),
        "p95": _percentile(lat_sorted, 95),
        "mean": round(sum(latencies) / len(latencies), 1) if latencies else 0.0,
        "max": round(max(latencies), 1) if latencies else 0.0,
    }
    return summary


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate llama-server on a PIGEON JSONL dataset.")
    parser.add_argument("--gold", type=Path, required=True, help="Gold dataset JSONL")
    parser.add_argument("--url", type=str, default="http://127.0.0.1:8080", help="llama-server base URL")
    parser.add_argument("--mode", choices=("free", "json_schema", "both"), default="both")
    parser.add_argument("--job-description", type=Path, default=DEFAULT_JOB_DESC)
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA)
    parser.add_argument("--out-dir", type=Path, default=None, help="Directory to write predictions & report JSON")
    parser.add_argument("--bootstrap", type=int, default=10_000)
    args = parser.parse_args(argv)

    rows = [json.loads(l) for l in args.gold.open("r", encoding="utf-8") if l.strip()]
    system_prompt = json.loads(args.job_description.read_text(encoding="utf-8"))["task_description"]
    json_schema = json.loads(args.schema.read_text(encoding="utf-8")) if args.schema.exists() else None

    modes = ["free", "json_schema"] if args.mode == "both" else [args.mode]
    if "json_schema" in modes and json_schema is None:
        raise FileNotFoundError(f"Schema file required for json_schema mode not found: {args.schema}")

    report: Dict[str, Any] = {"gold": str(args.gold), "url": args.url, "results": {}}
    for m in modes:
        out_preds = (args.out_dir / f"preds_{m}.jsonl") if args.out_dir else None
        report["results"][m] = run_mode(
            rows=rows,
            url=args.url,
            system_prompt=system_prompt,
            mode=m,
            json_schema=json_schema,
            out_preds=out_preds,
            n_bootstrap=args.bootstrap,
        )

    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out_dir:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        (args.out_dir / "report.json").write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
