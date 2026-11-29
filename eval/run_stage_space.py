"""Run all 33 stage combinations (11 floors x 3 cards) against local llama-server(s) on the M2 Air.

Outputs stage/stage_space_results.jsonl + SHA-256 checksum for README and v1.0-demo release tag (EVAL.md §4).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from eval.score import aggregate_scores, score_single

DEFAULT_SPACE_PATH = Path("stage/space.jsonl")
DEFAULT_OUT_PATH = Path("stage/stage_space_results.jsonl")
DEFAULT_JOB_DESC_PATH = Path("distil/ds2/job_description.json")
DEFAULT_SCHEMA_PATH = Path("codec/extraction.schema.json")


def call_llama_server(
    url: str,
    system_prompt: str,
    user_message: str,
    json_schema: Optional[Dict[str, Any]] = None,
    timeout_s: float = 120.0,
) -> Dict[str, Any]:
    endpoint = url.rstrip("/") + "/v1/chat/completions"
    payload: Dict[str, Any] = {
        "model": "local",
        "temperature": 0.0,
        "max_tokens": 512,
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
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(endpoint, data=data, headers={"Content-Type": "application/json"}, method="POST")
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    content = body["choices"][0]["message"]["content"]
    return {"content": content, "latency_ms": elapsed_ms}


def run_stage_space(
    space_path: Path,
    system_prompt: str,
    tuned_url: Optional[str] = None,
    base_url: Optional[str] = None,
    schema_path: Optional[Path] = DEFAULT_SCHEMA_PATH,
    out_path: Path = DEFAULT_OUT_PATH,
) -> Dict[str, Any]:
    rows = [json.loads(line) for line in space_path.open("r", encoding="utf-8") if line.strip()]
    json_schema = json.loads(schema_path.read_text(encoding="utf-8")) if (schema_path and schema_path.exists()) else None

    existing_by_id: Dict[str, Dict[str, Any]] = {}
    if out_path.exists() and (tuned_url is None or base_url is None):
        for line in out_path.open("r", encoding="utf-8"):
            if line.strip():
                rec = json.loads(line)
                existing_by_id[rec["id"]] = rec

    results: List[Dict[str, Any]] = []
    tuned_scores: List[Dict[str, Any]] = []
    base_scores: List[Dict[str, Any]] = []

    for row in rows:
        entry: Dict[str, Any] = dict(
            existing_by_id.get(
                row["id"],
                {
                    "id": row["id"],
                    "card": row["card"],
                    "floor": row["floor"],
                    "native_uk_verified": row.get("native_uk_verified", False),
                },
            )
        )

        if tuned_url:
            t_resp = call_llama_server(tuned_url, system_prompt, row["message"], json_schema=json_schema)
            t_score = score_single(row["label"], t_resp["content"], message=row["message"], tag=row.get("card"))
            tuned_scores.append(t_score)
            entry["tuned"] = {
                "raw": t_resp["content"],
                "latency_ms": t_resp["latency_ms"],
                "fixes_needed": t_score["fixes_needed"],
                "complete": t_score["complete"],
                "strict_safety": t_score["strict_safety"],
                "safety_failures": t_score["safety_failures"],
                "field_diffs": t_score["field_diffs"],
            }

        if base_url:
            b_resp = call_llama_server(base_url, system_prompt, row["message"], json_schema=json_schema)
            b_score = score_single(row["label"], b_resp["content"], message=row["message"], tag=row.get("card"))
            base_scores.append(b_score)
            entry["base"] = {
                "raw": b_resp["content"],
                "latency_ms": b_resp["latency_ms"],
                "fixes_needed": b_score["fixes_needed"],
                "complete": b_score["complete"],
                "strict_safety": b_score["strict_safety"],
                "safety_failures": b_score["safety_failures"],
                "field_diffs": b_score["field_diffs"],
            }

        results.append(entry)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fh:
        for r in results:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    sha256 = hashlib.sha256(out_path.read_bytes()).hexdigest()
    sha_file = out_path.with_suffix(".sha256")
    sha_file.write_text(f"{sha256}  {out_path.name}\n", encoding="utf-8")

    summary: Dict[str, Any] = {
        "count": len(results),
        "out_path": str(out_path),
        "sha256": sha256,
    }
    if tuned_scores:
        summary["tuned_summary"] = aggregate_scores(tuned_scores, n_bootstrap=1000)
        t_lats = sorted(r["tuned"]["latency_ms"] for r in results if "tuned" in r)
        summary["tuned_latency_ms"] = {
            "p50": t_lats[len(t_lats) // 2],
            "p95": t_lats[min(len(t_lats) - 1, int(0.95 * len(t_lats)))],
        }
    if base_scores:
        summary["base_summary"] = aggregate_scores(base_scores, n_bootstrap=1000)
        b_lats = sorted(r["base"]["latency_ms"] for r in results if "base" in r)
        summary["base_latency_ms"] = {
            "p50": b_lats[len(b_lats) // 2],
            "p95": b_lats[min(len(b_lats) - 1, int(0.95 * len(b_lats)))],
        }
    return summary


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Verify all 33 stage prompts on local llama-server(s).")
    parser.add_argument("--space", type=Path, default=DEFAULT_SPACE_PATH)
    parser.add_argument("--job-description", type=Path, default=DEFAULT_JOB_DESC_PATH)
    parser.add_argument("--tuned-url", type=str, default=None, help="Tuned server URL (e.g. http://127.0.0.1:8080)")
    parser.add_argument("--base-url", type=str, default=None, help="Base server URL (e.g. http://127.0.0.1:8081)")
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA_PATH, help="codec/extraction.schema.json path")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH)
    args = parser.parse_args(argv)
    if not args.tuned_url and not args.base_url:
        args.tuned_url = "http://127.0.0.1:8080"

    job_desc = json.loads(args.job_description.read_text(encoding="utf-8"))
    summary = run_stage_space(
        space_path=args.space,
        system_prompt=job_desc["task_description"],
        tuned_url=args.tuned_url,
        base_url=args.base_url,
        schema_path=args.schema,
        out_path=args.out,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
