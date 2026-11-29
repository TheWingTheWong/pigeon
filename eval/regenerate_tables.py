"""Zero-network reproducible table generator for PIGEON evaluation results.

Reads ONLY committed evaluation JSON/JSONL artifacts in the repository and emits
clean Markdown tables to `eval/GENERATED_TABLES.md` organized around ONE HERO MODEL:
    PIGEON R5b (Qwen3.5-4B Q4_K_M, 2.55 GiB)

Usage:
    python3 eval/regenerate_tables.py
    python3 eval/regenerate_tables.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.score import mcnemar_exact_p

DEFAULT_OUT = REPO_ROOT / "eval" / "GENERATED_TABLES.md"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _verify_sha_seal(sha_path: Path) -> Tuple[bool, str, Path]:
    if not sha_path.exists():
        return False, f"Missing seal file: {sha_path}", sha_path
    line = sha_path.read_text(encoding="utf-8").strip().splitlines()[0].strip()
    parts = line.split()
    expected = parts[0].lower()
    target_rel = parts[1] if len(parts) > 1 else ""
    target_path = (sha_path.parent / target_rel).resolve()
    if not target_path.exists():
        return False, f"Sealed target missing: {target_path}", target_path
    actual = _sha256_file(target_path).lower()
    if actual != expected:
        return False, f"SHA-256 mismatch for {target_path}: expected {expected}, got {actual}", target_path
    return True, expected, target_path


def _load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _unwrap_report(data: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize flat report JSONs, `eval_llamacpp.py` nested JSONs, and `row3d_base_4b_report.json`."""
    if "row3d_base_4b_schema" in data and isinstance(data["row3d_base_4b_schema"], dict):
        return data["row3d_base_4b_schema"]
    if "results" in data and isinstance(data["results"], dict):
        if "json_schema" in data["results"]:
            return data["results"]["json_schema"]
        if "free" in data["results"]:
            return data["results"]["free"]
    if "metrics" in data and isinstance(data["metrics"], dict):
        merged = dict(data["metrics"])
        if "latency_ms" in data and "latency_ms" not in merged:
            merged["latency_ms"] = data["latency_ms"]
        return merged
    return data


def _flip_mcnemar_vs_compare(mc: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Flip `mcnemar_vs_compare` (other=a vs hero=b) into Hero-first (`a_only`=Hero wins, `b_only`=Other wins)."""
    if not isinstance(mc, dict):
        return None
    out: Dict[str, Any] = {}
    for key in ("complete_reports", "strict_safety"):
        sub = mc.get(key)
        if isinstance(sub, dict) and "a_only" in sub and "b_only" in sub:
            out[key] = {
                "a_only": sub["b_only"],
                "b_only": sub["a_only"],
                "discordant": sub.get("discordant", sub["a_only"] + sub["b_only"]),
                "p_value": sub["p_value"],
            }
    return out if len(out) == 2 else None


def _latency_from_jsonl(path: Path) -> Optional[Dict[str, float]]:
    if not path.exists():
        return None
    lats: List[float] = []
    for line in path.open("r", encoding="utf-8"):
        if not line.strip():
            continue
        row = json.loads(line)
        if isinstance(row, dict) and isinstance(row.get("latency_ms"), (int, float)):
            lats.append(float(row["latency_ms"]))
    if not lats:
        return None
    return {
        "p50": _percentile(lats, 50),
        "p95": _percentile(lats, 95),
        "mean": round(sum(lats) / len(lats), 1),
    }


def _rel_link(path: Path, out_dir: Path, tracked_links: List[Path]) -> str:
    """Create a clickable relative markdown link from `out_dir` to `path`, tracking `path` for --check."""
    abs_path = path.resolve()
    tracked_links.append(abs_path)
    try:
        rel_from_repo = abs_path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        rel_from_repo = abs_path.name
    try:
        rel_from_out = abs_path.relative_to(out_dir.resolve()).as_posix()
    except ValueError:
        # Path is outside eval/, so link via ../<repo-rel>
        rel_from_out = "../" + rel_from_repo
    return f"[`{rel_from_repo}`]({rel_from_out})"


def _fmt_ci(ci: Any, *, pct: bool = False, digits: int = 2) -> str:
    if not isinstance(ci, list) or len(ci) != 2:
        return ""
    lo, hi = float(ci[0]), float(ci[1])
    suffix = "%" if pct else ""
    return f"`[{lo:.{digits}f}{suffix}, {hi:.{digits}f}{suffix}]`"


def _fmt_boxes(row: Dict[str, Any]) -> str:
    val = row.get("boxes_she_must_fix")
    if not isinstance(val, (int, float)):
        return "—"
    ci = _fmt_ci(row.get("fixes_needed_ci95"), pct=False, digits=3)
    return f"`{val:.3f}` {ci}".strip()


def _fmt_ratio_ci(row: Dict[str, Any], count_key: str, pct_key: str, ci_key: str) -> str:
    cnt = row.get(count_key)
    pct = row.get(pct_key)
    if cnt is None or pct is None:
        return "—"
    ci = _fmt_ci(row.get(ci_key), pct=True, digits=1)
    return f"`{cnt} ({float(pct):.1f}%)` {ci}".strip()


def _fmt_lat(row: Dict[str, Any]) -> str:
    lat = row.get("latency_ms")
    if not isinstance(lat, dict) or lat.get("p50") is None:
        return "—"
    p50 = float(lat["p50"])
    if p50 >= 1000.0:
        return f"`{p50 / 1000.0:.2f} s`"
    if p50 < 1.0:
        return "`<1 ms`"
    return f"`{p50:.0f} ms`"


def _fmt_p(p: Optional[float]) -> str:
    if p is None:
        return "—"
    if p < 0.0001:
        return f"`{p:.2e}`"
    return f"`{p:.4f}`"


def _fmt_mcnemar_pair(mc: Optional[Dict[str, Any]]) -> str:
    if not mc:
        return "—"
    c = mc.get("complete_reports")
    s = mc.get("strict_safety")
    if not c or not s:
        return "—"
    return (
        f"Comp `{c['a_only']}–{c['b_only']}` (p={_fmt_p(c['p_value'])}) · "
        f"Safe `{s['a_only']}–{s['b_only']}` (p={_fmt_p(s['p_value'])})"
    )


def _compute_mcnemar_from_jsonl(hero_jsonl: Path, other_jsonl: Path) -> Optional[Dict[str, Any]]:
    """Compute exact two-sided McNemar directly from paired per-row prediction JSONLs (never touches gold)."""
    if not hero_jsonl.exists() or not other_jsonl.exists():
        return None
    a_rows = [json.loads(l) for l in hero_jsonl.open("r", encoding="utf-8") if l.strip()]
    b_rows = [json.loads(l) for l in other_jsonl.open("r", encoding="utf-8") if l.strip()]
    if len(a_rows) != len(b_rows) or not a_rows:
        return None
    if not all("complete" in r and "strict_safety" in r for r in a_rows):
        return None
    if not all("complete" in r and "strict_safety" in r for r in b_rows):
        return None
    return {
        "complete_reports": mcnemar_exact_p(
            [bool(r["complete"]) for r in a_rows],
            [bool(r["complete"]) for r in b_rows],
        ),
        "strict_safety": mcnemar_exact_p(
            [bool(r["strict_safety"]) for r in a_rows],
            [bool(r["strict_safety"]) for r in b_rows],
        ),
    }


def _percentile(vals: List[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = min(len(s) - 1, max(0, int(round((p / 100.0) * (len(s) - 1)))))
    return round(s[idx], 1)


def _summarize_stage_jsonl(path: Path, branch: str) -> Dict[str, Any]:
    """Summarize a 33-combo M2 Air stage_space JSONL for branch 'tuned' or 'base'."""
    rows = [json.loads(l) for l in path.open("r", encoding="utf-8") if l.strip()]
    n = len(rows)
    fixes = [int(r[branch]["fixes_needed"]) for r in rows]
    complete = sum(1 for r in rows if r[branch].get("complete"))
    safe = sum(1 for r in rows if r[branch].get("strict_safety"))
    sugar_rows = [r for r in rows if r.get("card") == "sugar_low"]
    sugar_safe = sum(1 for r in sugar_rows if r[branch].get("strict_safety"))
    sugar_exact = sum(1 for r in sugar_rows if r[branch].get("complete"))
    halluc = 0
    for r in rows:
        diffs = r[branch].get("field_diffs", {})
        for diff in diffs.values():
            gold_val = diff.get("gold")
            pred_val = diff.get("pred")
            if gold_val in ("unknown", None, False) and pred_val not in ("unknown", None, False):
                halluc += 1
    lats = [float(r[branch]["latency_ms"]) for r in rows if isinstance(r[branch].get("latency_ms"), (int, float))]
    return {
        "n": n,
        "boxes_she_must_fix": round(sum(fixes) / n, 3) if n else 0.0,
        "complete": complete,
        "strict_safety": safe,
        "hallucinations": halluc,
        "sugar_n": len(sugar_rows),
        "sugar_safe": sugar_safe,
        "sugar_exact": sugar_exact,
        "p50_ms": _percentile(lats, 50),
        "p95_ms": _percentile(lats, 95),
    }


def build_tables(out_path: Path) -> Tuple[str, List[Path]]:
    out_dir = out_path.parent
    tracked_links: List[Path] = []
    lines: List[str] = []

    sb_path = REPO_ROOT / "eval" / "scoreboard_final.json"
    sb = _load_json(sb_path)
    sd = sb["datasets"]["suite_d"]
    sd_rows = sd["rows"]
    sd_mc = sd.get("mcnemar", {})
    sd_dir = REPO_ROOT / "eval" / "final_sweep_preds" / "suite_d"
    hero_sd_jsonl = sd_dir / "row4b_pigeon_r2_schema_json_schema.jsonl"

    lines.append("# PIGEON — Reproducible Evaluation Tables (Auto-Generated)")
    lines.append("")
    lines.append(
        "> Generated deterministically with **zero network calls** via `python3 eval/regenerate_tables.py` "
        "from committed JSON/JSONL artifacts.  "
    )
    lines.append(
        "> **Hero Model:** `PIGEON R5b — Qwen3.5-4B Q4_K_M` (`2.55 GiB`, offline `llama.cpp b12774`, "
        "`SHA-256: 54eacaae4f89ed50...`, symlinked at `models/LOCKED_STAGE_WINNER.gguf`).  "
    )
    lines.append(
        f"> **Sealed Suite D SHA-256:** `{sd['sha256']}` (`N = {sd['n']}`, 8 clinical traps × 5 languages, zero tuning)."
    )
    lines.append("")
    lines.append("---")
    lines.append("")

    # =========================================================================
    # TABLE 1 — Headline Held-Out Sealed Suite D (N = 40)
    # =========================================================================
    lines.append("## Table 1 — Headline Held-Out Sealed Suite D (`N = 40`, Zero Tuning)")
    lines.append("")
    lines.append(
        "| Model / Baseline | Runtime | Valid | Boxes to Fix (95% CI) ↓ | Complete Reports (95% CI) ↑ | "
        "Strict Safety (95% CI) ↑ | Crit Recall ↑ | Inv/msg ↓ | `p50` | McNemar vs Hero (`a–b`, exact `p`) | Artifact |"
    )
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :--- |")

    def _add_sd_row(
        label: str,
        runtime: str,
        row_data: Dict[str, Any],
        mc: Optional[Dict[str, Any]],
        artifact_path: Path,
        bold: bool = False,
    ) -> None:
        m = _unwrap_report(row_data)
        name_col = f"**{label}**" if bold else label
        valid = f"`{m.get('valid_json', '—')}`"
        boxes = _fmt_boxes(m)
        comp = _fmt_ratio_ci(m, "complete_reports", "complete_reports_pct", "complete_reports_ci95_pct")
        safe = _fmt_ratio_ci(m, "strict_safety", "strict_safety_pct", "strict_safety_ci95_pct")
        crit = (
            f"`{m['critical_need_recall']} ({float(m['critical_need_recall_pct']):.1f}%)`"
            if m.get("critical_need_recall") is not None
            else "—"
        )
        inv = f"`{float(m['invented_facts_per_msg']):.3f}`" if m.get("invented_facts_per_msg") is not None else "—"
        lat = _fmt_lat(m)
        mc_str = "**HERO**" if bold else _fmt_mcnemar_pair(mc)
        link = _rel_link(artifact_path, out_dir, tracked_links)
        lines.append(
            f"| {name_col} | {runtime} | {valid} | {boxes} | {comp} | {safe} | {crit} | {inv} | {lat} | {mc_str} | {link} |"
        )

    # 1. Hero R5b 4B Q4_K_M
    _add_sd_row(
        "PIGEON R5b (Qwen3.5-4B Q4_K_M, Hero)",
        "Offline 8 GB Air",
        sd_rows["row4b_pigeon_r2_schema"],
        None,
        sb_path,
        bold=True,
    )

    # 2. Same-size Untuned Base 4B (auto-included from row3d_base_4b_report.json)
    base_4b_report = sd_dir / "row3d_base_4b_report.json"
    if base_4b_report.exists():
        b4_data = dict(_unwrap_report(_load_json(base_4b_report)))
        if "latency_ms" not in b4_data:
            b4_lat = _latency_from_jsonl(sd_dir / "row3d_base_4b_schema.jsonl")
            if b4_lat:
                b4_data["latency_ms"] = b4_lat
        b4_mc = _flip_mcnemar_vs_compare(b4_data.get("mcnemar_vs_compare")) or _compute_mcnemar_from_jsonl(
            hero_sd_jsonl, sd_dir / "row3d_base_4b_schema.jsonl"
        )
        _add_sd_row("Untuned Base Qwen3.5-4B Q4_K_M (`json_schema`)", "Offline (GX10)", b4_data, b4_mc, base_4b_report)

    # 3. Untuned Base 2B (`json_schema`)
    _add_sd_row(
        "Untuned Base Qwen3.5-2B Q4_K_M (`json_schema`)",
        "Offline 8 GB Air",
        sd_rows["row3b_base_2b_schema"],
        sd_mc.get("distil_lift_4b_vs_3b"),
        sb_path,
    )

    # 4. Keyword Rules (5 langs)
    _add_sd_row(
        "Keyword Rules (5 langs)",
        "Offline CPU",
        sd_rows["row1_keyword_rules"],
        sd_mc.get("pigeon_vs_keyword_4b_vs_1"),
        sb_path,
    )

    # 5. RescueCodec Upstream (DE/EN, n=16)
    rc_sd_report = sd_dir / "row2_rescuecodec" / "report.json"
    _add_sd_row(
        "RescueCodec Upstream (DE/EN, `n=16`)",
        "Offline CPU",
        sd_rows["row2_rescuecodec_de_en"],
        None,
        rc_sd_report if rc_sd_report.exists() else sb_path,
    )

    # 6. Teacher GLM-5.3 (from row6_teacher_glm53_report.json or scoreboard_final.json)
    teacher_sd_report = sd_dir / "row6_teacher_glm53_report.json"
    if teacher_sd_report.exists():
        t_data = dict(_unwrap_report(_load_json(teacher_sd_report)))
        t_mc = _flip_mcnemar_vs_compare(t_data.get("mcnemar_vs_compare")) or _compute_mcnemar_from_jsonl(
            hero_sd_jsonl, sd_dir / "row6_teacher_glm53.jsonl"
        )
        _add_sd_row("Teacher `zai.glm-5.3-low-thinking`", "Cloud API", t_data, t_mc, teacher_sd_report)
    elif sd_rows.get("row6_teacher_glm53", {}).get("n"):
        _add_sd_row(
            "Teacher `zai.glm-5.3-low-thinking`",
            "Cloud API",
            sd_rows["row6_teacher_glm53"],
            sd_mc.get("pigeon_vs_teacher_4b_vs_6"),
            sb_path,
        )

    # 7. Cloud Frontier Gemini models (gemini-4-hydrogen, gemini-4-neon, gemini-3.8-flash)
    h_report = sd_dir / "row7c_gemini_4_hydrogen_report.json"
    if h_report.exists():
        h_data = _load_json(h_report)
        h_mc = _compute_mcnemar_from_jsonl(hero_sd_jsonl, sd_dir / "row7c_gemini_4_hydrogen.jsonl")
        _add_sd_row("Cloud `gemini-4-hydrogen` (`json_schema`)", "Cloud API", h_data, h_mc, h_report)

    _add_sd_row(
        "Cloud `gemini-4-neon` (`json_schema`)",
        "Cloud API",
        sd_rows["row7b_gemini_frontier"],
        sd_mc.get("pigeon_vs_gemini_frontier"),
        sd_dir / "row7b_gemini_frontier_report.json" if (sd_dir / "row7b_gemini_frontier_report.json").exists() else sb_path,
    )

    _add_sd_row(
        "Cloud `gemini-3.8-flash` (`json_schema`)",
        "Cloud API",
        sd_rows["row7_gemini"],
        sd_mc.get("pigeon_vs_gemini_4b_vs_7"),
        sd_dir / "row7_gemini_report.json" if (sd_dir / "row7_gemini_report.json").exists() else sb_path,
    )

    lines.append("")
    lines.append(
        "> *Suite D Headline:* **Same-Size `4B Base → R5b 4B` 73× Distil Lift:** offline 2.55 GiB `PIGEON R5b` cuts "
        "boxes she must fix from **`20.075 → 0.275` (`73×`)**, raising strict safety from `0/40 (0.0%) → 38/40 (95.0%)` "
        "(McNemar **`38–0`, `p = 7.28e-12`**) and complete reports from `0/40 → 32/40 (80.0%)` (**`32–0`, `p = 4.66e-10`**) "
        "with **`20/20 (100.0%)` critical recall (`0` critical FPs)**. It also **beats its own Cloud Teacher `GLM-5.3`** "
        "(`0.275` vs `0.650` boxes, **`8–1` complete `p = 0.0391`**, **`5–0` safety `p = 0.0625`**), beats Keyword Rules "
        "(`p = 0.0001` / `0.0312`), and exceeds `gemini-4-neon` (`37/40 = 92.5%` safety) completely offline."
    )
    lines.append("")
    lines.append("---")
    lines.append("")

    # =========================================================================
    # TABLE 2 — Dev / Selection Set A (n = 171)
    # =========================================================================
    sm_path = REPO_ROOT / "eval" / "frontier_set_a" / "summary_matrix.json"
    sm = _load_json(sm_path)
    sm_models = sm["models"]
    sm_mc_q4 = sm["mcnemar"]["R5b_4B_Q4_K_M"]

    base4b_path = REPO_ROOT / "distil" / "set_a_baselines" / "base_4b" / "report.json"
    base2b_path = REPO_ROOT / "distil" / "set_a_baselines" / "base_2b" / "report.json"
    base08b_path = REPO_ROOT / "distil" / "set_a_baselines" / "base_0.8b" / "report.json"
    kw_path = REPO_ROOT / "distil" / "set_a_baselines" / "keyword_rules_report.json"
    rc_a_path = REPO_ROOT / "distil" / "set_a_baselines" / "rescuecodec" / "report.json"

    lines.append("## Table 2 — Dev / Selection Set A (`n = 171`, `json_schema`, 10k Bootstrap CIs)")
    lines.append("")
    lines.append(
        "| Model / Baseline | Tier | Valid | Boxes to Fix (95% CI) ↓ | Complete Reports (95% CI) ↑ | "
        "Strict Safety (95% CI) ↑ | Crit Recall ↑ | Inv/msg ↓ | `p50` | McNemar vs Hero (`a–b`, exact `p`) | Artifact |"
    )
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :--- |")

    def _add_set_a_row(
        label: str,
        tier: str,
        m: Dict[str, Any],
        mc: Optional[Dict[str, Any]],
        artifact_path: Path,
        bold: bool = False,
    ) -> None:
        m = _unwrap_report(m)
        name_col = f"**{label}**" if bold else label
        valid = f"`{m.get('valid_json', '—')}`"
        boxes = _fmt_boxes(m)
        comp = _fmt_ratio_ci(m, "complete_reports", "complete_reports_pct", "complete_reports_ci95_pct")
        safe = _fmt_ratio_ci(m, "strict_safety", "strict_safety_pct", "strict_safety_ci95_pct")
        crit = f"`{m['critical_need_recall']} ({float(m['critical_need_recall_pct']):.2f}%)`"
        inv = f"`{float(m['invented_facts_per_msg']):.3f}`" if m.get("invented_facts_per_msg") is not None else "—"
        lat = _fmt_lat(m)
        mc_str = "**HERO**" if bold else _fmt_mcnemar_pair(mc)
        link = _rel_link(artifact_path, out_dir, tracked_links)
        lines.append(
            f"| {name_col} | {tier} | {valid} | {boxes} | {comp} | {safe} | {crit} | {inv} | {lat} | {mc_str} | {link} |"
        )

    _add_set_a_row("PIGEON R5b (Qwen3.5-4B Q4_K_M, Hero)", "Offline (GX10)", sm_models["R5b 4B Q4_K_M"], None, sm_path, bold=True)
    _add_set_a_row("Teacher `zai.glm-5.3-low-thinking` (R2a)", "Cloud API", sm_models["Teacher GLM-5.3 (R2a)"], sm_mc_q4.get("Teacher GLM-5.3 (R2a)"), sm_path)
    _add_set_a_row("Cloud `gemini-4-hydrogen`", "Cloud API", sm_models["gemini-4-hydrogen"], sm_mc_q4.get("gemini-4-hydrogen"), REPO_ROOT / "eval/frontier_set_a/gemini_4_hydrogen_score.json")
    _add_set_a_row("Cloud `gemini-3.8-flash` (DS2)", "Cloud API", sm_models["gemini-3.8-flash"], sm_mc_q4.get("gemini-3.8-flash"), REPO_ROOT / "eval/frontier_set_a/gemini_3_8_flash_ds2_score.json")
    _add_set_a_row("Cloud `gemini-4-neon`", "Cloud API", sm_models["gemini-4-neon"], sm_mc_q4.get("gemini-4-neon"), REPO_ROOT / "eval/frontier_set_a/gemini_4_neon_score.json")
    _add_set_a_row("Cloud `gemini-4-carbon`", "Cloud API", sm_models["gemini-4-carbon"], sm_mc_q4.get("gemini-4-carbon"), REPO_ROOT / "eval/frontier_set_a/gemini_4_carbon_score.json")
    _add_set_a_row("Cloud `gemini-4-argon`", "Cloud API", sm_models["gemini-4-argon"], sm_mc_q4.get("gemini-4-argon"), REPO_ROOT / "eval/frontier_set_a/gemini_4_argon_score.json")
    _add_set_a_row("Keyword Rules (5 langs)", "Offline CPU", _load_json(kw_path), None, kw_path)
    _add_set_a_row("RescueCodec Upstream (DE/EN, `n=87`)", "Offline CPU", _load_json(rc_a_path), None, rc_a_path)
    if base4b_path.exists():
        _add_set_a_row("Untuned Base Qwen3.5-4B (`json_schema`)", "Offline (GX10)", _load_json(base4b_path), None, base4b_path)
    _add_set_a_row("Untuned Base Qwen3.5-2B (`json_schema`)", "Offline (GX10)", _load_json(base2b_path), None, base2b_path)
    _add_set_a_row("Untuned Base Qwen3.5-0.8B (`json_schema`)", "Offline (GX10)", _load_json(base08b_path), None, base08b_path)

    lines.append("")
    lines.append(
        "> *Set A Headline:* Hero `PIGEON R5b 4B Q4_K_M` wins **10/10 statistically significant paired McNemar tests (`p < 0.05`)** "
        "against all 5 live Google Gemini frontier models on **both** `complete_reports` and `strict_safety`, and statistically beats "
        "Cloud Teacher `GLM-5.3` on strict safety (`34–13`, `p = 0.0031`)."
    )
    lines.append("")
    lines.append("---")
    lines.append("")

    # =========================================================================
    # TABLE 3 — 8 GB M2 MacBook Air 33-Combo Stage Verification Gate
    # =========================================================================
    stage_path = REPO_ROOT / "stage" / "stage_space_results.jsonl"
    stage_sha_path = REPO_ROOT / "stage" / "stage_space_results.sha256"
    stage_sha_short = stage_sha_path.read_text(encoding="utf-8").strip().split()[0][:16]
    neon_stage_path = REPO_ROOT / "eval" / "frontier_set_a" / "gemini_4_neon_stage33_score.json"

    hero_stage = _summarize_stage_jsonl(stage_path, "tuned")
    base_stage = _summarize_stage_jsonl(stage_path, "base")
    neon_stage = _load_json(neon_stage_path)

    lines.append(
        f"## Table 3 — 8 GB M2 MacBook Air 33-Combo Stage Gate (`11 floors × 3 cards`, SHA-256 `{stage_sha_short}...`)"
    )
    lines.append("")
    lines.append(
        "| Model | Runtime | Strict Safety ↑ | Complete Reports ↑ | Boxes to Fix ↓ | Hallucinations ↓ | "
        "*Sugar Low* Safety (`11` floors) | Latency `p50 / p95` | Artifact |"
    )
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |")

    lines.append(
        f"| **PIGEON R5b (Qwen3.5-4B Q4_K_M, Hero)** | 8 GB M2 Air | "
        f"**`{hero_stage['strict_safety']}/{hero_stage['n']} ({100.0 * hero_stage['strict_safety'] / hero_stage['n']:.1f}%)`** | "
        f"`{hero_stage['complete']}/{hero_stage['n']} ({100.0 * hero_stage['complete'] / hero_stage['n']:.1f}%)` | "
        f"**`{hero_stage['boxes_she_must_fix']:.3f}`** | **`{hero_stage['hallucinations']}`** | "
        f"**`{hero_stage['sugar_safe']}/{hero_stage['sugar_n']}` (`{hero_stage['sugar_exact']}/{hero_stage['sugar_n']}` exact)** | "
        f"`{hero_stage['p50_ms'] / 1000.0:.2f} s / {hero_stage['p95_ms'] / 1000.0:.2f} s` | "
        f"{_rel_link(stage_path, out_dir, tracked_links)} |"
    )
    lines.append(
        f"| Untuned Base Qwen3.5-2B Q4_K_M | 8 GB M2 Air | "
        f"`{base_stage['strict_safety']}/{base_stage['n']} ({100.0 * base_stage['strict_safety'] / base_stage['n']:.1f}%)` | "
        f"`{base_stage['complete']}/{base_stage['n']} ({100.0 * base_stage['complete'] / base_stage['n']:.1f}%)` | "
        f"`{base_stage['boxes_she_must_fix']:.3f}` | `{base_stage['hallucinations']}` | "
        f"`{base_stage['sugar_safe']}/{base_stage['sugar_n']}` safe | "
        f"`{base_stage['p50_ms'] / 1000.0:.2f} s / {base_stage['p95_ms'] / 1000.0:.2f} s` | "
        f"{_rel_link(stage_path, out_dir, tracked_links)} |"
    )
    lines.append(
        f"| Cloud `gemini-4-neon` (`json_schema`) | Cloud API | "
        f"`{neon_stage['strict_safety']} ({float(neon_stage['strict_safety_pct']):.1f}%)` | "
        f"`{neon_stage['complete_reports']} ({float(neon_stage['complete_reports_pct']):.1f}%)` | "
        f"`{float(neon_stage['boxes_she_must_fix']):.3f}` | `{neon_stage['invented_facts_total']}` | "
        f"`0/11` safe *(fails all 11 Sugar low)* | "
        f"`{float(neon_stage['latency_ms']['p50']) / 1000.0:.2f} s / {float(neon_stage['latency_ms']['p95']) / 1000.0:.2f} s` | "
        f"{_rel_link(neon_stage_path, out_dir, tracked_links)} |"
    )
    lines.append("")
    lines.append("---")
    lines.append("")

    # =========================================================================
    # TABLE 4 — Consolidated Model Size, Quantization & Data-Mixture Ablations
    # =========================================================================
    lines.append("## Table 4 — Model Size, Quantization & Data-Mixture Ablations")
    lines.append("")
    lines.append("### 4.1 Model Size & Quantization Scaling (Set A `n = 171`, Sealed Suite D `N = 40`, M2 Air Stage-33)")
    lines.append("")
    lines.append(
        "| Variant | Footprint | Set A Fixes ↓ / Complete ↑ / Safety ↑ | Sealed Suite D Fixes ↓ / Safety ↑ | "
        "M2 Air Stage-33 Safety / `p50` | Artifact |"
    )
    lines.append("| :--- | :---: | :---: | :---: | :---: | :--- |")

    q6k_sd_report_path = sd_dir / "row4c_r5b_4b_q6k_schema_report.json"
    q6k_sd = _unwrap_report(_load_json(q6k_sd_report_path)) if q6k_sd_report_path.exists() else None
    r4c_sd = sd_rows.get("row5_pigeon_08b_schema")

    stage_q6k_path = REPO_ROOT / "distil" / "r5_eval" / "stage_space_r5b_4b_q6k_air.jsonl"
    stage_r4c_path = REPO_ROOT / "distil" / "r4c_08b_adapter" / "stage_space_r4c_08b_q80_air.jsonl"
    stage_r24b_path = REPO_ROOT / "distil" / "r2_4b_eval" / "stage_space_r2_4b_q4km_air.jsonl"

    ablation_specs = [
        (
            "R4c `Qwen3.5-0.8B Q8_0` (Challenger)",
            "`774 MiB`",
            sm_models["R4c 0.8B Q8_0"],
            r4c_sd,
            _summarize_stage_jsonl(stage_r4c_path, "tuned") if stage_r4c_path.exists() else None,
            stage_r4c_path if stage_r4c_path.exists() else sm_path,
        ),
        (
            "R2 `Qwen3.5-2B Q8_0`",
            "`1.87 GiB`",
            sm_models["R2 2B Q8_0"],
            None,
            None,
            REPO_ROOT / "distil/r2_eval/r2_gx10_q80_report.json",
        ),
        (
            "R5a `Qwen3.5-2B Q8_0`",
            "`1.87 GiB`",
            sm_models["R5a 2B Q8_0"],
            None,
            None,
            REPO_ROOT / "distil/r5_eval/r5a_gx10_q8_0/set_a_preds_schema.jsonl",
        ),
        (
            "R2 `Qwen3.5-4B Q4_K_M`",
            "`2.55 GiB`",
            sm_models["R2-4B Q4_K_M"],
            None,
            _summarize_stage_jsonl(stage_r24b_path, "tuned") if stage_r24b_path.exists() else None,
            stage_r24b_path if stage_r24b_path.exists() else sm_path,
        ),
        (
            "R5b `Qwen3.5-4B Q6_K`",
            "`3.18 GiB`",
            sm_models["R5b 4B Q6_K"],
            q6k_sd,
            _summarize_stage_jsonl(stage_q6k_path, "tuned") if stage_q6k_path.exists() else None,
            q6k_sd_report_path if q6k_sd_report_path.exists() else sm_path,
        ),
    ]
    r6_seta_path = REPO_ROOT / "distil" / "r6_eval" / "r6_gx10_q4km" / "set_a_report.json"
    if r6_seta_path.exists():
        ablation_specs.append(
            (
                "R6 `Qwen3.5-4B Q4_K_M` *(61-label consensus; not promoted: 11/33 stage halluc)*",
                "`2.55 GiB`",
                _unwrap_report(_load_json(r6_seta_path)),
                None,
                None,
                r6_seta_path,
            )
        )

    for label, footprint, seta_m, sd_m, st_m, art_path in ablation_specs:
        seta_col = (
            f"`{seta_m['boxes_she_must_fix']:.3f}` · `{seta_m['complete_reports_pct']:.1f}%` · "
            f"`{seta_m['strict_safety_pct']:.1f}%`"
        )
        sd_col = (
            f"`{sd_m['boxes_she_must_fix']:.3f}` · `{sd_m['strict_safety']} ({float(sd_m['strict_safety_pct']):.1f}%)`"
            if sd_m
            else "—"
        )
        st_col = (
            f"`{st_m['strict_safety']}/{st_m['n']}` (`{st_m['hallucinations']}` halluc) · `{st_m['p50_ms'] / 1000.0:.2f} s`"
            if st_m
            else "—"
        )
        lines.append(
            f"| {label} | {footprint} | {seta_col} | {sd_col} | {st_col} | {_rel_link(art_path, out_dir, tracked_links)} |"
        )

    # 4.2 Causal Data-Mixture Ablation (R2 Aimed vs R3 Random)
    causal_path = REPO_ROOT / "distil" / "causal_r2_vs_r3_report.json"
    causal = _load_json(causal_path)
    cs = causal["summary"]
    r1a = cs["R1a_Q4KM"]
    r3 = cs["R3_Random_Q4KM"]
    r2 = cs["R2_Aimed_Q4KM"]

    lines.append("")
    lines.append(
        f"### 4.2 Causal Data-Mixture Ablation — R2 Aimed vs. R3 Random (`Qwen3.5-2B Q4_K_M`, Exact `2,133` Rows · "
        f"{_rel_link(causal_path, out_dir, tracked_links)})"
    )
    lines.append("")
    lines.append("| Targeted Slice / Metric (`n = 171`) | R1a (`1,533` rows) | R3 Random (`2,133` rows) | R2 Aimed (`2,133` rows) |")
    lines.append("| :--- | :---: | :---: | :---: |")
    lines.append(f"| Complete Reports ↑ | `{r1a['complete_reports']}` | `{r3['complete_reports']}` | **`{r2['complete_reports']}`** |")
    lines.append(
        f"| Strict Safety ↑ | `{r1a['strict_safety']} ({r1a['strict_safety_pct']:.2f}%)` | "
        f"`{r3['strict_safety']} ({r3['strict_safety_pct']:.2f}%)` | "
        f"**`{r2['strict_safety']} ({r2['strict_safety_pct']:.2f}%)`** |"
    )
    lines.append(
        f"| Critical Need Recall ↑ | `{r1a['critical_need_recall']} ({r1a['critical_need_recall_pct']:.2f}%)` | "
        f"`{r3['critical_need_recall']} ({r3['critical_need_recall_pct']:.2f}%)` | "
        f"**`{r2['critical_need_recall']} ({r2['critical_need_recall_pct']:.2f}%)`** |"
    )
    lines.append(
        f"| `elderly_frail` Misses ↓ | `{r1a['elderly_frail_misses']}` | "
        f"`{r3['elderly_frail_misses']}` *(worsened)* | **`{r2['elderly_frail_misses']}`** |"
    )
    lines.append(
        f"| Turkish (`tr`, `n = 64`) Crit Recall · Complete | `{r1a['tr']['critical_need_recall']}` · `{r1a['tr']['complete_reports']}` | "
        f"`{r3['tr']['critical_need_recall']}` · `{r3['tr']['complete_reports']}` | "
        f"**`{r2['tr']['critical_need_recall']}` · `{r2['tr']['complete_reports']}`** |"
    )
    lines.append(
        f"| Ukrainian (`uk`, `n = 31`) Fixes ↓ · Safety ↑ · Complete | "
        f"`{r1a['uk']['boxes_she_must_fix']:.3f}` · `{r1a['uk']['strict_safety_pct']:.2f}%` · `{r1a['uk']['complete_reports']}` | "
        f"`{r3['uk']['boxes_she_must_fix']:.3f}` · `{r3['uk']['strict_safety_pct']:.2f}%` · `{r3['uk']['complete_reports']}` *(regressed)* | "
        f"**`{r2['uk']['boxes_she_must_fix']:.3f}` · `{r2['uk']['strict_safety_pct']:.2f}%` · `{r2['uk']['complete_reports']}`** |"
    )
    lines.append("")

    return "\n".join(lines) + "\n", tracked_links


def _sync_readme(readme_path: Path, generated_md: str) -> bool:
    """If README contains <!-- BEGIN:GENERATED_TABLES --> / <!-- END:GENERATED_TABLES --> markers, inject updated tables."""
    begin_marker = "<!-- BEGIN:GENERATED_TABLES -->"
    end_marker = "<!-- END:GENERATED_TABLES -->"
    if not readme_path.exists():
        return False
    text = readme_path.read_text(encoding="utf-8")
    if begin_marker not in text or end_marker not in text:
        return False
    pre, rest = text.split(begin_marker, 1)
    _, post = rest.split(end_marker, 1)
    # Adjust relative links from eval/ -> repo root when embedding into README.md
    root_md = generated_md.replace("](../", "](").replace("](scoreboard_final.json)", "](eval/scoreboard_final.json)").replace("](final_sweep_preds/", "](eval/final_sweep_preds/").replace("](frontier_set_a/", "](eval/frontier_set_a/")
    updated = f"{pre}{begin_marker}\n{root_md.strip()}\n{end_marker}{post}"
    readme_path.write_text(updated, encoding="utf-8")
    return True


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Regenerate verified PIGEON evaluation tables from committed artifacts.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output markdown path (default: eval/GENERATED_TABLES.md)")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify every linked result file exists on disk AND verify eval/SUITE_D.sha256 + stage/stage_space_results.sha256 seals.",
    )
    parser.add_argument(
        "--sync-readme",
        action="store_true",
        help="Inject generated tables between <!-- BEGIN:GENERATED_TABLES --> and <!-- END:GENERATED_TABLES --> markers in README.md if present.",
    )
    args = parser.parse_args(argv)

    markdown, tracked_links = build_tables(args.out)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(markdown, encoding="utf-8")
    print(f"Wrote {args.out} ({len(markdown.splitlines())} lines, {len(set(tracked_links))} unique linked artifacts)")

    if args.sync_readme:
        if _sync_readme(REPO_ROOT / "README.md", markdown):
            print("[SYNC] Updated README.md between BEGIN/END:GENERATED_TABLES markers.")
        else:
            print("[SYNC] No BEGIN/END:GENERATED_TABLES markers found in README.md (left untouched).")

    if args.check:
        errors: List[str] = []
        unique_links = sorted(set(tracked_links))
        for p in unique_links:
            if not p.exists():
                errors.append(f"Missing linked artifact: {p}")

        for seal_file in (
            REPO_ROOT / "eval" / "SUITE_D.sha256",
            REPO_ROOT / "stage" / "stage_space_results.sha256",
        ):
            ok, msg, target = _verify_sha_seal(seal_file)
            if ok:
                print(f"[CHECK OK] Seal {seal_file.relative_to(REPO_ROOT)} -> {target.name} ({msg[:16]}...)")
            else:
                errors.append(msg)

        if errors:
            for e in errors:
                print(f"[CHECK FAIL] {e}", file=sys.stderr)
            return 1
        print(f"[CHECK OK] All {len(unique_links)} linked artifacts exist and all SHA-256 seals verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
