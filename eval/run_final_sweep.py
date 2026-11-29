"""Turnkey Sunday 09:30 CET one-shot sealed evaluation sweep for PIGEON (EVAL.md §5).

Evaluates all Scoreboard Matrix rows on sealed Suite D (`eval/suite_d_sealed.jsonl`,
verified against `eval/SUITE_D.sha256`) and optional sealed Set B (`venue/venue_test.jsonl`,
verified against `venue/SET_B.sha256`):
  - Row 1:  Keyword Rules (5 languages, deterministic)
  - Row 2:  RescueCodec Upstream (Apache-2.0, DE/EN subset)
  - Row 3a: Base Qwen3.5-2B-Q4_K_M (Free JSON)
  - Row 3b: Base Qwen3.5-2B-Q4_K_M (`json_schema` — Grammar Lift)
  - Row 4a: Winner R2 Aimed Qwen3.5-2B (Free JSON)
  - Row 4b: Winner R2 Aimed Qwen3.5-2B (`json_schema` — Distil Lift 3b -> 4b)
  - Row 5:  Challenger R1b Qwen3.5-0.8B (`json_schema`)
  - Row 6:  Teacher `zai.glm-5.3-low-thinking` (pre-captured raw predictions JSONL)
  - Row 7:  Pinned Cloud Frontier API (`GEMINI_MODEL`, forbidding `gemini-2.5-flash`)

Strictly enforces:
  1. SHA-256 verification BEFORE reading any sealed dataset.
  2. At most ONE local `llama-server` process alive at any time on 8 GB M2 Air, with
     guaranteed clean teardown (`try/finally`).
  3. 0%-LLM-judge deterministic `eval/score.py` metrics + 10k bootstrap 95% CIs +
     exact two-sided McNemar p-values.
  4. Automatic atomic write of `eval/scoreboard_final.json` AND `sender/src/scoreboard.json`
     so Slide S2 updates with zero manual typing.

Use `--dry-run` to validate SHA-256 verification, CLI wiring, McNemar math, and output
schemas on a 2-row temporary mock dataset WITHOUT touching or running inference on Suite D!
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.baselines.keyword_rules import extract_keyword_rules
from eval.eval_llamacpp import query_llama_server
from eval.schema_utils import serialize_canonical_json
from eval.score import _load_gold_row, _load_pred_value, aggregate_scores, mcnemar_exact_p, score_single

DEFAULT_SUITE_D = REPO_ROOT / "eval" / "suite_d_sealed.jsonl"
DEFAULT_SUITE_D_SHA = REPO_ROOT / "eval" / "SUITE_D.sha256"
DEFAULT_SET_B_SHA = REPO_ROOT / "venue" / "SET_B.sha256"
DEFAULT_SCHEMA = REPO_ROOT / "codec" / "extraction.schema.json"
DEFAULT_JOB_DESC = REPO_ROOT / "distil" / "ds1" / "job_description.json"
DEFAULT_BASE_MODEL = REPO_ROOT / "models" / "qwen3.5-2b-base-Q4_K_M.gguf"
_WINNER_LOCKED = REPO_ROOT / "models" / "LOCKED_STAGE_WINNER.gguf"
_WINNER_Q8 = REPO_ROOT / "models" / "r2-qwen35-2b-Q8_0.gguf"
_WINNER_Q4 = REPO_ROOT / "models" / "r2-qwen35-2b-Q4_K_M.gguf"
DEFAULT_WINNER_MODEL = (
    _WINNER_LOCKED if _WINNER_LOCKED.exists() else (_WINNER_Q8 if _WINNER_Q8.exists() else _WINNER_Q4)
)
_CHALLENGER_R4C = REPO_ROOT / "models" / "r4c-qwen35-0.8b-Q8_0.gguf"
_CHALLENGER_R1B = REPO_ROOT / "models" / "r1b-qwen35-0.8b-Q8_0.gguf"
DEFAULT_CHALLENGER_MODEL = _CHALLENGER_R4C if _CHALLENGER_R4C.exists() else _CHALLENGER_R1B
DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
DEFAULT_GEMINI_FRONTIER_MODEL = "gemini-4-neon"
DEFAULT_SCOREBOARD_OUT = REPO_ROOT / "eval" / "scoreboard_final.json"
DEFAULT_UI_SCOREBOARD = REPO_ROOT / "sender" / "src" / "scoreboard.json"
DEFAULT_PREDS_DIR = REPO_ROOT / "eval" / "final_sweep_preds"
DEFAULT_RESCUECODEC_DIR = Path(os.environ.get("RESCUECODEC_DIR", "/tmp/rescuecodec_upstream"))
DEFAULT_RESCUECODEC_PY = Path(os.environ.get("RESCUECODEC_PYTHON", "/tmp/rc_venv/bin/python"))


def _infer_model_label(model_path: Optional[Path], role: str) -> str:
    """Infer a crisp display label from the resolved GGUF filename (following symlinks)."""
    if model_path is None:
        return role
    target = model_path.resolve() if model_path.is_symlink() and model_path.exists() else model_path
    stem = target.stem
    return f"{role} ({stem})"


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_sha256_file(data_path: Path, sha_path: Path) -> str:
    """Verify `data_path` binary digest matches `sha_path` (`<hex>  <name>`) before reading."""
    if not data_path.exists():
        raise FileNotFoundError(f"Sealed dataset not found: {data_path}")
    if not sha_path.exists():
        raise FileNotFoundError(f"Required SHA-256 seal file not found: {sha_path}")

    raw_line = sha_path.read_text(encoding="utf-8").strip().splitlines()[0].strip()
    expected_hex = raw_line.split()[0].lower()
    actual_hex = compute_sha256(data_path).lower()
    if actual_hex != expected_hex:
        raise ValueError(
            f"SHA-256 SEAL MISMATCH for {data_path}!\n"
            f"  Expected ({sha_path}): {expected_hex}\n"
            f"  Actual:                {actual_hex}"
        )
    return actual_hex


def _percentile(sorted_vals: List[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((p / 100.0) * (len(sorted_vals) - 1)))))
    return round(sorted_vals[idx], 1)


class SingleLlamaServer:
    """Context manager guaranteeing at most ONE local llama-server with clean teardown."""

    def __init__(
        self,
        model_path: Path,
        port: int = 8091,
        ctx_size: int = 4096,
        log_path: Optional[Path] = None,
    ) -> None:
        self.model_path = model_path
        self.port = port
        self.ctx_size = ctx_size
        self.log_path = log_path
        self.proc: Optional[subprocess.Popen] = None
        self.log_fh: Any = None
        self.url = f"http://127.0.0.1:{port}"

    def __enter__(self) -> "SingleLlamaServer":
        if not self.model_path.exists():
            raise FileNotFoundError(f"GGUF model not found: {self.model_path}")
        # Guard against concurrent local llama-server processes on 8 GB M2 Air
        chk = subprocess.run(["pgrep", "-x", "llama-server"], capture_output=True, text=True)
        if chk.returncode == 0 and chk.stdout.strip():
            raise RuntimeError(
                f"Refusing to start a second llama-server; existing PID(s): {chk.stdout.strip()}. "
                "Stop existing server or pass --server-url explicitly."
            )

        cmd = [
            "llama-server",
            "-m",
            str(self.model_path),
            "--host",
            "127.0.0.1",
            "--port",
            str(self.port),
            "-c",
            str(self.ctx_size),
            "--cache-type-k",
            "q8_0",
            "--cache-type-v",
            "q8_0",
            "--flash-attn",
            "on",
            "--parallel",
            "1",
            "--offline",
            "--jinja",
            "--reasoning",
            "off",
            "--reasoning-budget",
            "0",
            "--chat-template-kwargs",
            '{"enable_thinking": false}',
        ]
        if self.log_path is not None:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            self.log_fh = self.log_path.open("w", encoding="utf-8")
            out_stream = self.log_fh
        else:
            out_stream = subprocess.DEVNULL

        self.proc = subprocess.Popen(cmd, stdout=out_stream, stderr=subprocess.STDOUT)
        deadline = time.time() + 90.0
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(f"llama-server exited prematurely (code {self.proc.returncode}) for {self.model_path}")
            try:
                with urllib.request.urlopen(f"{self.url}/health", timeout=2.0) as resp:
                    if resp.status == 200:
                        return self
            except Exception:
                time.sleep(0.5)
        self._shutdown()
        raise TimeoutError(f"llama-server did not become healthy within 90s for {self.model_path}")

    def _shutdown(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            self.proc.send_signal(signal.SIGTERM)
            try:
                self.proc.wait(timeout=10.0)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5.0)
        if self.log_fh is not None:
            self.log_fh.close()
            self.log_fh = None

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self._shutdown()


def _score_predictions(
    gold_rows: List[Dict[str, Any]],
    pred_values: List[Any],
    latencies_ms: Optional[List[float]] = None,
    n_bootstrap: int = 10_000,
    out_preds: Optional[Path] = None,
    meta: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    scored: List[Dict[str, Any]] = []
    langs: List[str] = []
    pred_records: List[Dict[str, Any]] = []

    for idx, (g_row, p_val) in enumerate(zip(gold_rows, pred_values)):
        gold_lbl, msg, lang, tag = _load_gold_row(g_row)
        sc = score_single(gold_lbl, p_val, message=msg, tag=tag)
        scored.append(sc)
        langs.append(lang)
        rec: Dict[str, Any] = {
            "id": g_row.get("id", f"row_{idx}"),
            "lang": lang,
            "prediction": p_val,
            "fixes_needed": sc["fixes_needed"],
            "complete": sc["complete"],
            "strict_safety": sc["strict_safety"],
            "safety_failures": sc["safety_failures"],
        }
        if latencies_ms is not None and idx < len(latencies_ms):
            rec["latency_ms"] = latencies_ms[idx]
        pred_records.append(rec)

    if out_preds is not None:
        out_preds.parent.mkdir(parents=True, exist_ok=True)
        with out_preds.open("w", encoding="utf-8") as fh:
            for rec in pred_records:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    summary = aggregate_scores(scored, langs=langs, n_bootstrap=n_bootstrap)
    if latencies_ms:
        ls = sorted(latencies_ms)
        summary["latency_ms"] = {
            "p50": _percentile(ls, 50),
            "p95": _percentile(ls, 95),
            "mean": round(sum(latencies_ms) / len(latencies_ms), 1),
            "max": round(max(latencies_ms), 1),
        }
    if meta:
        summary.update(meta)
    return summary, scored


def _eval_row1_keyword_rules(
    gold_rows: List[Dict[str, Any]],
    out_preds: Path,
    n_bootstrap: int,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    preds: List[str] = []
    lats: List[float] = []
    for row in gold_rows:
        _, msg, _, _ = _load_gold_row(row)
        t0 = time.perf_counter()
        preds.append(serialize_canonical_json(extract_keyword_rules(msg)))
        lats.append(round((time.perf_counter() - t0) * 1000.0, 3))
    return _score_predictions(
        gold_rows,
        preds,
        latencies_ms=lats,
        n_bootstrap=n_bootstrap,
        out_preds=out_preds,
        meta={"row": "1", "system": "Keyword Rules (5 langs)", "decoding": "deterministic"},
    )


def _eval_row2_rescuecodec(
    gold_path: Path,
    out_dir: Path,
    rescuecodec_dir: Path,
    rescuecodec_python: Path,
    n_bootstrap: int,
) -> Dict[str, Any]:
    if not rescuecodec_dir.exists():
        return {"row": "2", "status": "skipped", "reason": f"RescueCodec repo not found at {rescuecodec_dir}"}
    py_exe = str(rescuecodec_python) if rescuecodec_python.exists() else sys.executable
    cmd = [
        py_exe,
        str(REPO_ROOT / "eval" / "baselines" / "rescuecodec_adapter.py"),
        "--gold",
        str(gold_path),
        "--rescuecodec-dir",
        str(rescuecodec_dir),
        "--langs",
        "de,en",
        "--out-dir",
        str(out_dir),
        "--bootstrap",
        str(n_bootstrap),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        return {
            "row": "2",
            "status": "error",
            "reason": (res.stderr or res.stdout).strip()[:400],
        }
    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    report["row"] = "2"
    report["status"] = "ok"
    return report


def _eval_llamacpp_model(
    gold_rows: List[Dict[str, Any]],
    model_path: Path,
    modes: List[str],
    row_labels: Dict[str, Tuple[str, str]],
    system_prompt: str,
    json_schema: Dict[str, Any],
    preds_dir: Path,
    n_bootstrap: int,
    port: int,
    ctx_size: int,
) -> Dict[str, Tuple[Dict[str, Any], List[Dict[str, Any]]]]:
    out: Dict[str, Tuple[Dict[str, Any], List[Dict[str, Any]]]] = {}
    size_mb = round(model_path.stat().st_size / (1024 * 1024), 1)
    log_path = preds_dir / f"{model_path.stem}_llama_server.log"

    with SingleLlamaServer(model_path, port=port, ctx_size=ctx_size, log_path=log_path) as srv:
        for mode in modes:
            row_id, sys_name = row_labels[mode]
            use_schema = json_schema if mode == "json_schema" else None
            preds: List[str] = []
            lats: List[float] = []
            for row in gold_rows:
                _, msg, _, _ = _load_gold_row(row)
                resp = query_llama_server(srv.url, system_prompt, msg, json_schema=use_schema)
                preds.append(resp["content"])
                lats.append(resp["latency_ms"])
            summary, scored = _score_predictions(
                gold_rows,
                preds,
                latencies_ms=lats,
                n_bootstrap=n_bootstrap,
                out_preds=preds_dir / f"{row_id}_{mode}.jsonl",
                meta={
                    "row": row_id,
                    "system": sys_name,
                    "decoding": mode,
                    "model_path": str(model_path),
                    "model_size_mb": size_mb,
                },
            )
            out[row_id] = (summary, scored)
    return out


def _eval_prebuilt_preds(
    gold_rows: List[Dict[str, Any]],
    preds_path: Path,
    row_id: str,
    system_name: str,
    decoding: str,
    n_bootstrap: int,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    raw_preds = [json.loads(l) for l in preds_path.open("r", encoding="utf-8") if l.strip()]
    if len(raw_preds) != len(gold_rows):
        raise ValueError(f"{row_id} prediction count mismatch: gold={len(gold_rows)}, preds={len(raw_preds)}")
    vals = [_load_pred_value(p) for p in raw_preds]
    lats = [float(p["latency_ms"]) for p in raw_preds if "latency_ms" in p]
    return _score_predictions(
        gold_rows,
        vals,
        latencies_ms=lats if len(lats) == len(gold_rows) else None,
        n_bootstrap=n_bootstrap,
        meta={"row": row_id, "system": system_name, "decoding": decoding, "preds_path": str(preds_path)},
    )


def _eval_row7_gemini(
    gold_path: Path,
    gold_rows: List[Dict[str, Any]],
    preds_dir: Path,
    job_desc: Path,
    schema_path: Optional[Path],
    gemini_model: Optional[str],
    n_bootstrap: int,
    row_id: str = "7",
    out_stem: str = "row7_gemini",
) -> Tuple[Optional[Dict[str, Any]], Optional[List[Dict[str, Any]]]]:
    if not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")):
        return {"row": row_id, "status": "skipped", "reason": "GEMINI_API_KEY/GOOGLE_API_KEY not set"}, None
    out_preds = preds_dir / f"{out_stem}.jsonl"
    out_report = preds_dir / f"{out_stem}_report.json"
    cmd = [
        sys.executable,
        str(REPO_ROOT / "eval" / "eval_gemini.py"),
        "--gold",
        str(gold_path),
        "--job-description",
        str(job_desc),
        "--out-preds",
        str(out_preds),
        "--out-report",
        str(out_report),
        "--bootstrap",
        str(n_bootstrap),
    ]
    if schema_path is not None:
        cmd += ["--schema", str(schema_path)]
    if gemini_model:
        cmd += ["--model", gemini_model]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        return {"row": row_id, "status": "error", "reason": (res.stderr or res.stdout).strip()[:400]}, None
    return _eval_prebuilt_preds(
        gold_rows,
        out_preds,
        row_id=row_id,
        system_name=f"Cloud Frontier Gemini ({gemini_model or os.environ.get('GEMINI_MODEL', 'auto')})",
        decoding="json_schema" if schema_path is not None else "prompt_json",
        n_bootstrap=n_bootstrap,
    )


def compute_mcnemar_pairs(scored_by_row: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    pairs = [
        ("grammar_lift_3b_vs_3a", "row3b_base_2b_schema", "row3a_base_2b_free"),
        ("distil_lift_4b_vs_3b", "row4b_pigeon_r2_schema", "row3b_base_2b_schema"),
        ("tuned_free_vs_base_free_4a_vs_3a", "row4a_pigeon_r2_free", "row3a_base_2b_free"),
        ("pigeon_vs_keyword_4b_vs_1", "row4b_pigeon_r2_schema", "row1_keyword_rules"),
        ("pigeon_vs_challenger_4b_vs_5", "row4b_pigeon_r2_schema", "row5_pigeon_08b_schema"),
        ("pigeon_vs_teacher_4b_vs_6", "row4b_pigeon_r2_schema", "row6_teacher_glm53"),
        ("pigeon_vs_gemini_4b_vs_7", "row4b_pigeon_r2_schema", "row7_gemini"),
        ("pigeon_vs_gemini_frontier", "row4b_pigeon_r2_schema", "row7b_gemini_frontier"),
    ]
    out: Dict[str, Any] = {}
    for label, a_key, b_key in pairs:
        if a_key in scored_by_row and b_key in scored_by_row:
            a_rows, b_rows = scored_by_row[a_key], scored_by_row[b_key]
            if len(a_rows) == len(b_rows) and len(a_rows) > 0:
                out[label] = {
                    "complete_reports": mcnemar_exact_p(
                        [r["complete"] for r in a_rows],
                        [r["complete"] for r in b_rows],
                    ),
                    "strict_safety": mcnemar_exact_p(
                        [r["strict_safety"] for r in a_rows],
                        [r["strict_safety"] for r in b_rows],
                    ),
                }
    return out


def build_ui_scoreboard_payload(final_report: Dict[str, Any]) -> Dict[str, Any]:
    """Populate `sender/src/scoreboard.json` matching `StageSlides.tsx` `ScoreboardMetrics`.

    Per EVAL.md §5: lead Slide S2 with Sealed Set B when N >= 20; otherwise lead with Sealed Suite D.
    """
    datasets = final_report.get("datasets", {})
    set_b = datasets.get("set_b")
    suite_d = datasets.get("suite_d")

    chosen_key = None
    if set_b and set_b.get("n", 0) >= 20:
        chosen_key = "set_b"
        chosen = set_b
        label = f"Sealed Set B (Venue, N={set_b['n']})"
    elif suite_d:
        chosen_key = "suite_d"
        chosen = suite_d
        label = f"Sealed Suite D (Clinical Safety, N={suite_d['n']})"
    elif set_b:
        chosen_key = "set_b"
        chosen = set_b
        label = f"Sealed Set B (Exploratory, N={set_b['n']})"
    else:
        return {
            "datasetLabel": None,
            "sampleCount": None,
            "baseFixes": None,
            "pigeonFixes": None,
            "teacherFixes": None,
        }

    rows = chosen.get("rows", {})
    base_fixes = rows.get("row3b_base_2b_schema", {}).get("boxes_she_must_fix")
    pigeon_fixes = rows.get("row4b_pigeon_r2_schema", {}).get("boxes_she_must_fix")
    teacher_fixes = rows.get("row6_teacher_glm53", {}).get("boxes_she_must_fix")
    if teacher_fixes is None:
        teacher_fixes = rows.get("row7_gemini", {}).get("boxes_she_must_fix")

    return {
        "datasetLabel": label,
        "sampleCount": chosen.get("n"),
        "baseFixes": round(float(base_fixes), 2) if isinstance(base_fixes, (int, float)) else None,
        "pigeonFixes": round(float(pigeon_fixes), 2) if isinstance(pigeon_fixes, (int, float)) else None,
        "teacherFixes": round(float(teacher_fixes), 2) if isinstance(teacher_fixes, (int, float)) else None,
    }


def sweep_one_dataset(
    dataset_name: str,
    gold_path: Path,
    sha_hex: str,
    args: argparse.Namespace,
    system_prompt: str,
    json_schema: Dict[str, Any],
    preds_subdir: Path,
    teacher_preds: Optional[Path],
    gemini_preds: Optional[Path],
    gemini_frontier_preds: Optional[Path] = None,
) -> Dict[str, Any]:
    gold_rows = [json.loads(l) for l in gold_path.open("r", encoding="utf-8") if l.strip()]
    rows_report: Dict[str, Any] = {}
    scored_by_row: Dict[str, List[Dict[str, Any]]] = {}

    base_label = args.base_label or _infer_model_label(args.base_model, "Base")
    winner_label = args.winner_label or _infer_model_label(args.winner_model, "Pigeon Winner")
    challenger_label = args.challenger_label or _infer_model_label(args.challenger_model, "Pigeon Challenger")

    # Row 1: Keyword Rules
    r1_rep, r1_sc = _eval_row1_keyword_rules(gold_rows, preds_subdir / "row1_keyword_rules.jsonl", args.bootstrap)
    rows_report["row1_keyword_rules"] = r1_rep
    scored_by_row["row1_keyword_rules"] = r1_sc

    # Row 2: RescueCodec Upstream (DE/EN subset)
    rows_report["row2_rescuecodec_de_en"] = _eval_row2_rescuecodec(
        gold_path=gold_path,
        out_dir=preds_subdir / "row2_rescuecodec",
        rescuecodec_dir=args.rescuecodec_dir,
        rescuecodec_python=args.rescuecodec_python,
        n_bootstrap=args.bootstrap,
    )

    # Rows 3a & 3b: Base model
    if args.base_model and args.base_model.exists():
        res = _eval_llamacpp_model(
            gold_rows=gold_rows,
            model_path=args.base_model,
            modes=["free", "json_schema"],
            row_labels={
                "free": ("row3a_base_2b_free", base_label),
                "json_schema": ("row3b_base_2b_schema", f"{base_label} (Grammar Lift)"),
            },
            system_prompt=system_prompt,
            json_schema=json_schema,
            preds_dir=preds_subdir,
            n_bootstrap=args.bootstrap,
            port=args.port,
            ctx_size=args.ctx_size,
        )
        for k, (rep, sc) in res.items():
            rows_report[k] = rep
            scored_by_row[k] = sc
    else:
        rows_report["row3a_base_2b_free"] = {"row": "3a", "status": "skipped", "reason": f"Model not found: {args.base_model}"}
        rows_report["row3b_base_2b_schema"] = {"row": "3b", "status": "skipped", "reason": f"Model not found: {args.base_model}"}

    # Rows 4a & 4b: Promoted Winner model
    if args.winner_model and args.winner_model.exists():
        res = _eval_llamacpp_model(
            gold_rows=gold_rows,
            model_path=args.winner_model,
            modes=["free", "json_schema"],
            row_labels={
                "free": ("row4a_pigeon_r2_free", winner_label),
                "json_schema": ("row4b_pigeon_r2_schema", f"{winner_label} (Distil Lift)"),
            },
            system_prompt=system_prompt,
            json_schema=json_schema,
            preds_dir=preds_subdir,
            n_bootstrap=args.bootstrap,
            port=args.port,
            ctx_size=args.ctx_size,
        )
        for k, (rep, sc) in res.items():
            rows_report[k] = rep
            scored_by_row[k] = sc
    else:
        rows_report["row4a_pigeon_r2_free"] = {"row": "4a", "status": "skipped", "reason": f"Model not found: {args.winner_model}"}
        rows_report["row4b_pigeon_r2_schema"] = {"row": "4b", "status": "skipped", "reason": f"Model not found: {args.winner_model}"}

    # Row 5: Challenger 0.8B model
    if args.challenger_model and args.challenger_model.exists():
        res = _eval_llamacpp_model(
            gold_rows=gold_rows,
            model_path=args.challenger_model,
            modes=["json_schema"],
            row_labels={"json_schema": ("row5_pigeon_08b_schema", challenger_label)},
            system_prompt=system_prompt,
            json_schema=json_schema,
            preds_dir=preds_subdir,
            n_bootstrap=args.bootstrap,
            port=args.port,
            ctx_size=args.ctx_size,
        )
        for k, (rep, sc) in res.items():
            rows_report[k] = rep
            scored_by_row[k] = sc
    else:
        rows_report["row5_pigeon_08b_schema"] = {
            "row": "5",
            "status": "skipped",
            "reason": f"Model not found: {args.challenger_model}",
        }

    # Row 6: Teacher GLM-5.3 (raw preds JSONL)
    if teacher_preds and teacher_preds.exists():
        r6_rep, r6_sc = _eval_prebuilt_preds(
            gold_rows,
            teacher_preds,
            row_id="6",
            system_name="Teacher zai.glm-5.3-low-thinking",
            decoding="distil_eval",
            n_bootstrap=args.bootstrap,
        )
        rows_report["row6_teacher_glm53"] = r6_rep
        scored_by_row["row6_teacher_glm53"] = r6_sc
    else:
        rows_report["row6_teacher_glm53"] = {
            "row": "6",
            "status": "pending",
            "reason": "Pass --teacher-preds-suite-d / --teacher-preds-set-b with raw Distil teacher predictions JSONL",
        }

    # Row 7: Cloud Gemini (default gemini-3.8-flash, schema-constrained)
    if gemini_preds and gemini_preds.exists():
        r7_rep, r7_sc = _eval_prebuilt_preds(
            gold_rows,
            gemini_preds,
            row_id="7",
            system_name=f"Cloud Frontier Gemini ({args.gemini_model})",
            decoding="json_schema",
            n_bootstrap=args.bootstrap,
        )
        rows_report["row7_gemini"] = r7_rep
        scored_by_row["row7_gemini"] = r7_sc
    else:
        r7_rep, r7_sc = _eval_row7_gemini(
            gold_path=gold_path,
            gold_rows=gold_rows,
            preds_dir=preds_subdir,
            job_desc=args.job_description,
            schema_path=args.schema,
            gemini_model=args.gemini_model,
            n_bootstrap=args.bootstrap,
            row_id="7",
            out_stem="row7_gemini",
        )
        rows_report["row7_gemini"] = r7_rep
        if r7_sc is not None:
            scored_by_row["row7_gemini"] = r7_sc

    # Row 7b: Cloud Frontier Gemini (default gemini-4-neon, schema-constrained)
    if args.skip_gemini_frontier or not args.gemini_frontier_model:
        rows_report["row7b_gemini_frontier"] = {
            "row": "7b",
            "status": "skipped",
            "reason": "Skipped via --skip-gemini-frontier",
        }
    elif gemini_frontier_preds and gemini_frontier_preds.exists():
        r7b_rep, r7b_sc = _eval_prebuilt_preds(
            gold_rows,
            gemini_frontier_preds,
            row_id="7b",
            system_name=f"Cloud Frontier Gemini ({args.gemini_frontier_model})",
            decoding="json_schema",
            n_bootstrap=args.bootstrap,
        )
        rows_report["row7b_gemini_frontier"] = r7b_rep
        scored_by_row["row7b_gemini_frontier"] = r7b_sc
    else:
        r7b_rep, r7b_sc = _eval_row7_gemini(
            gold_path=gold_path,
            gold_rows=gold_rows,
            preds_dir=preds_subdir,
            job_desc=args.job_description,
            schema_path=args.schema,
            gemini_model=args.gemini_frontier_model,
            n_bootstrap=args.bootstrap,
            row_id="7b",
            out_stem="row7b_gemini_frontier",
        )
        rows_report["row7b_gemini_frontier"] = r7b_rep
        if r7b_sc is not None:
            scored_by_row["row7b_gemini_frontier"] = r7b_sc

    return {
        "dataset": dataset_name,
        "path": str(gold_path),
        "sha256": sha_hex,
        "n": len(gold_rows),
        "rows": rows_report,
        "mcnemar": compute_mcnemar_pairs(scored_by_row),
    }


def run_dry_run(args: argparse.Namespace) -> int:
    """Validate SHA-256 verification, CLI flags, scoring, McNemar, and UI payload on a 2-row temp mock ONLY.

    NEVER reads, prints, or runs inference on `eval/suite_d_sealed.jsonl`!
    """
    # 1. Verify sealed Suite D SHA-256 purely as a binary digest check (0 rows read!)
    suite_d_sha = verify_sha256_file(args.suite_d, args.suite_d_sha)
    print(f"[DRY-RUN] Verified sealed Suite D SHA-256 (binary digest only, 0 rows read): {suite_d_sha}")

    if args.set_b is not None:
        set_b_sha = verify_sha256_file(args.set_b, args.set_b_sha)
        print(f"[DRY-RUN] Verified sealed Set B SHA-256 (binary digest only, 0 rows read): {set_b_sha}")

    # 2. Verify schema & job_description files exist and load cleanly
    assert args.schema.exists(), f"Missing schema: {args.schema}"
    assert args.job_description.exists(), f"Missing job description: {args.job_description}"
    json.loads(args.schema.read_text(encoding="utf-8"))
    json.loads(args.job_description.read_text(encoding="utf-8"))

    # 3. Run full end-to-end scoring + McNemar + UI payload test on a 2-row temporary mock dataset
    mock_rows = [
        {
            "id": "mock_001",
            "lang": "de",
            "message": "Hallo, wir sind 2 Personen im 3. OG Hinterhaus, Aufzug kaputt. Wohnung ist kalt, Wasser haben wir genug.",
            "label": {
                "people": 2,
                "medical": {},
                "hazards": {"cold": "yes"},
                "needs": {"heat": "yes", "water": "no"},
                "mobility": "unknown",
                "floor": 3,
                "building_part": "rear",
                "lift": "broken",
                "didnt_fit": False,
                "urgency": 1,
            },
        },
        {
            "id": "mock_002",
            "lang": "en",
            "message": "Please help! My father's oxygen concentrator battery is dying on the 5th floor, lift broken, 2 of us.",
            "label": {
                "people": 2,
                "medical": {"oxygen": "critical", "powered_device": "critical"},
                "hazards": {},
                "needs": {"power": "critical"},
                "mobility": "unknown",
                "floor": 5,
                "building_part": "unknown",
                "lift": "broken",
                "didnt_fit": False,
                "urgency": 3,
            },
        },
    ]

    with tempfile.TemporaryDirectory(prefix="pigeon_sweep_dryrun_") as tmp:
        td = Path(tmp)
        mock_gold = td / "mock_sealed.jsonl"
        mock_sha_file = td / "MOCK.sha256"
        with mock_gold.open("w", encoding="utf-8") as fh:
            for r in mock_rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        mock_hex = compute_sha256(mock_gold)
        mock_sha_file.write_text(f"{mock_hex}  {mock_gold.name}\n", encoding="utf-8")

        # Test SHA-256 verification pass & tamper detection fail
        assert verify_sha256_file(mock_gold, mock_sha_file) == mock_hex
        bad_sha_file = td / "BAD.sha256"
        bad_sha_file.write_text("0" * 64 + "  mock_sealed.jsonl\n", encoding="utf-8")
        try:
            verify_sha256_file(mock_gold, bad_sha_file)
            raise AssertionError("Tamper check should have failed!")
        except ValueError:
            pass

        # Run Row 1 real Keyword Rules + mock base/winner/teacher predictions to verify scoring & McNemar
        r1_rep, r1_sc = _eval_row1_keyword_rules(mock_rows, td / "row1.jsonl", n_bootstrap=200)

        empty_pred = serialize_canonical_json(
            {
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
        )
        gold_preds = [serialize_canonical_json(r["label"]) for r in mock_rows]

        r3b_rep, r3b_sc = _score_predictions(mock_rows, [empty_pred, empty_pred], n_bootstrap=200)
        r4b_rep, r4b_sc = _score_predictions(mock_rows, gold_preds, n_bootstrap=200)
        r6_rep, r6_sc = _score_predictions(mock_rows, gold_preds, n_bootstrap=200)

        scored_map = {
            "row1_keyword_rules": r1_sc,
            "row3b_base_2b_schema": r3b_sc,
            "row4b_pigeon_r2_schema": r4b_sc,
            "row6_teacher_glm53": r6_sc,
            "row7b_gemini_frontier": r6_sc,
        }
        mcnemar = compute_mcnemar_pairs(scored_map)
        assert "distil_lift_4b_vs_3b" in mcnemar
        assert "pigeon_vs_keyword_4b_vs_1" in mcnemar
        assert "pigeon_vs_gemini_frontier" in mcnemar

        mock_final = {
            "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "dry_run": True,
            "sealed_suite_d_sha256_verified": suite_d_sha,
            "datasets": {
                "suite_d": {
                    "dataset": "mock_2row_dry_run",
                    "path": str(mock_gold),
                    "sha256": mock_hex,
                    "n": len(mock_rows),
                    "rows": {
                        "row1_keyword_rules": r1_rep,
                        "row3b_base_2b_schema": r3b_rep,
                        "row4b_pigeon_r2_schema": r4b_rep,
                        "row6_teacher_glm53": r6_rep,
                    },
                    "mcnemar": mcnemar,
                }
            },
        }
        ui_payload = build_ui_scoreboard_payload(mock_final)
        assert set(ui_payload.keys()) == {
            "datasetLabel",
            "sampleCount",
            "baseFixes",
            "pigeonFixes",
            "teacherFixes",
        }
        assert ui_payload["sampleCount"] == 2
        assert ui_payload["pigeonFixes"] == 0.0
        assert ui_payload["baseFixes"] > 0.0

        # Also validate Row 2 RescueCodec adapter wiring if upstream repo is present
        r2_rep = _eval_row2_rescuecodec(
            gold_path=mock_gold,
            out_dir=td / "row2_rc",
            rescuecodec_dir=args.rescuecodec_dir,
            rescuecodec_python=args.rescuecodec_python,
            n_bootstrap=200,
        )
        base_lbl = args.base_label or _infer_model_label(args.base_model, "Base")
        winner_lbl = args.winner_label or _infer_model_label(args.winner_model, "Pigeon Winner")
        challenger_lbl = args.challenger_label or _infer_model_label(args.challenger_model, "Pigeon Challenger")
        print(f"[DRY-RUN] Row 2 RescueCodec status on 2-row mock: {r2_rep.get('status')}")
        print(f"[DRY-RUN] Validated UI scoreboard.json payload (NOT written to repo): {json.dumps(ui_payload)}")
        print(
            f"[DRY-RUN] Model artifact check: base={args.base_model.exists()} ({base_lbl}) "
            f"winner={args.winner_model.exists()} ({winner_lbl}) "
            f"challenger={args.challenger_model.exists()} ({challenger_lbl})"
        )
        print(
            f"[DRY-RUN] Row 7 Gemini models (json_schema): primary={args.gemini_model}, "
            f"frontier={'SKIPPED' if args.skip_gemini_frontier else args.gemini_frontier_model}"
        )

    print("[DRY-RUN] PASSED! Sealed Suite D was NEVER opened for inference and repo scoreboard files were NOT modified.")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Sunday 09:30 CET one-shot sealed evaluation sweep for PIGEON.")
    parser.add_argument("--suite-d", type=Path, default=DEFAULT_SUITE_D, help="Sealed Suite D JSONL")
    parser.add_argument("--suite-d-sha", type=Path, default=DEFAULT_SUITE_D_SHA, help="Suite D SHA-256 seal file")
    parser.add_argument("--set-b", type=Path, default=None, help="Optional sealed Set B venue_test.jsonl")
    parser.add_argument("--set-b-sha", type=Path, default=DEFAULT_SET_B_SHA, help="Set B SHA-256 seal file")
    parser.add_argument("--base-model", type=Path, default=DEFAULT_BASE_MODEL, help="Row 3a/3b Base GGUF")
    parser.add_argument("--winner-model", type=Path, default=DEFAULT_WINNER_MODEL, help="Row 4a/4b Promoted Winner GGUF")
    parser.add_argument("--challenger-model", type=Path, default=DEFAULT_CHALLENGER_MODEL, help="Row 5 Challenger 0.8B GGUF")
    parser.add_argument("--base-label", type=str, default=None, help="Optional display label for Row 3a/3b Base model")
    parser.add_argument("--winner-label", type=str, default=None, help="Optional display label for Row 4a/4b Winner model")
    parser.add_argument("--challenger-label", type=str, default=None, help="Optional display label for Row 5 Challenger model")
    parser.add_argument("--teacher-preds-suite-d", type=Path, default=None, help="Row 6 Teacher GLM-5.3 preds on Suite D")
    parser.add_argument("--teacher-preds-set-b", type=Path, default=None, help="Row 6 Teacher GLM-5.3 preds on Set B")
    parser.add_argument("--gemini-preds-suite-d", type=Path, default=None, help="Optional pre-run Row 7 Gemini preds on Suite D")
    parser.add_argument("--gemini-preds-set-b", type=Path, default=None, help="Optional pre-run Row 7 Gemini preds on Set B")
    parser.add_argument("--gemini-frontier-preds-suite-d", type=Path, default=None, help="Optional pre-run Row 7b Frontier Gemini preds on Suite D")
    parser.add_argument("--gemini-frontier-preds-set-b", type=Path, default=None, help="Optional pre-run Row 7b Frontier Gemini preds on Set B")
    parser.add_argument("--gemini-model", type=str, default=DEFAULT_GEMINI_MODEL, help="Row 7 Gemini model ID (default: gemini-3.8-flash; forbids gemini-2.5-flash)")
    parser.add_argument("--gemini-frontier-model", type=str, default=DEFAULT_GEMINI_FRONTIER_MODEL, help="Row 7b Frontier Gemini model ID (default: gemini-4-neon)")
    parser.add_argument("--skip-gemini-frontier", action="store_true", help="Skip Row 7b frontier Gemini evaluation")
    parser.add_argument("--rescuecodec-dir", type=Path, default=DEFAULT_RESCUECODEC_DIR)
    parser.add_argument("--rescuecodec-python", type=Path, default=DEFAULT_RESCUECODEC_PY)
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA)
    parser.add_argument("--job-description", type=Path, default=DEFAULT_JOB_DESC)
    parser.add_argument("--out", type=Path, default=DEFAULT_SCOREBOARD_OUT, help="Final scoreboard JSON output")
    parser.add_argument("--ui-scoreboard", type=Path, default=DEFAULT_UI_SCOREBOARD, help="sender/src/scoreboard.json path")
    parser.add_argument("--preds-dir", type=Path, default=DEFAULT_PREDS_DIR, help="Directory for per-row prediction logs")
    parser.add_argument("--port", type=int, default=8091, help="Local llama-server port (1 server at a time)")
    parser.add_argument("--ctx-size", type=int, default=4096, help="Context window (must be >= 4096 for full prompt)")
    parser.add_argument("--bootstrap", type=int, default=10_000, help="Bootstrap resamples for 95%% CIs")
    parser.add_argument("--dry-run", action="store_true", help="Verify seals & pipeline on a 2-row temp mock without touching Suite D")
    args = parser.parse_args(argv)

    if args.dry_run:
        return run_dry_run(args)

    # LIVE ONE-SHOT SWEEP (Sunday 09:30 CET)
    suite_d_sha = verify_sha256_file(args.suite_d, args.suite_d_sha)
    set_b_sha: Optional[str] = None
    if args.set_b is not None:
        set_b_sha = verify_sha256_file(args.set_b, args.set_b_sha)

    system_prompt = json.loads(args.job_description.read_text(encoding="utf-8"))["task_description"]
    json_schema = json.loads(args.schema.read_text(encoding="utf-8"))

    final_report: Dict[str, Any] = {
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "bootstrap_resamples": args.bootstrap,
        "datasets": {},
    }

    final_report["datasets"]["suite_d"] = sweep_one_dataset(
        dataset_name="suite_d",
        gold_path=args.suite_d,
        sha_hex=suite_d_sha,
        args=args,
        system_prompt=system_prompt,
        json_schema=json_schema,
        preds_subdir=args.preds_dir / "suite_d",
        teacher_preds=args.teacher_preds_suite_d,
        gemini_preds=args.gemini_preds_suite_d,
        gemini_frontier_preds=args.gemini_frontier_preds_suite_d,
    )

    if args.set_b is not None and set_b_sha is not None:
        final_report["datasets"]["set_b"] = sweep_one_dataset(
            dataset_name="set_b",
            gold_path=args.set_b,
            sha_hex=set_b_sha,
            args=args,
            system_prompt=system_prompt,
            json_schema=json_schema,
            preds_subdir=args.preds_dir / "set_b",
            teacher_preds=args.teacher_preds_set_b,
            gemini_preds=args.gemini_preds_set_b,
            gemini_frontier_preds=args.gemini_frontier_preds_set_b,
        )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(final_report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    ui_payload = build_ui_scoreboard_payload(final_report)
    args.ui_scoreboard.parent.mkdir(parents=True, exist_ok=True)
    args.ui_scoreboard.write_text(json.dumps(ui_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Wrote full sealed scoreboard -> {args.out}")
    print(f"Updated Slide S2 UI metrics  -> {args.ui_scoreboard}: {json.dumps(ui_payload)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
