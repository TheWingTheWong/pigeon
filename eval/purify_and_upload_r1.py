"""Purify downloaded Distil synthetic train JSONL into a clean, leak-free, deduplicated dataset dir."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.audit_data import audit_file
from eval.check_leakage import check_jsonl_file, normalize_text


def detect_lang(s: str) -> str:
    if re.search(r"[\u0600-\u06FF]", s):
        return "ar"
    if re.search(r"[\u0400-\u04FF]", s):
        return "uk"
    if re.search(
        r"[ğüşöçıĞÜŞÖÇİ]|\b(?:kat|katta|asansor|asansör|kisi|kisiyiz|kişi|kişiyiz|yok|var|annem|babam|esim|eşim|yardim|yardım|lutfen|lütfen|komsu|komşu|evde|benim)\b",
        s,
    ):
        return "tr"
    if re.search(
        r"[äöüßÄÖÜ]|\b(?:und|nicht|wir|hier|stock|aufzug|bitte|wohnung|hilfe|heizung|og|eg|mein|meine|sind|haben|kein|keine|nachbar)\b",
        s,
        re.I,
    ):
        return "de"
    return "en"


def main() -> int:
    parser = argparse.ArgumentParser(description="Purify synthetic Distil train data & assemble upload directory.")
    parser.add_argument("--raw-train", type=Path, required=True)
    parser.add_argument("--gold-seeds", type=Path, default=REPO_ROOT / "distil" / "ds1" / "train.jsonl")
    parser.add_argument("--test-set", type=Path, default=REPO_ROOT / "distil" / "set_a_clean.jsonl")
    parser.add_argument("--config", type=Path, default=REPO_ROOT / "distil" / "ds2" / "config.yaml")
    parser.add_argument("--job-desc", type=Path, default=REPO_ROOT / "distil" / "ds2" / "job_description.json")
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    stage_space = REPO_ROOT / "stage" / "space.jsonl"
    tmp_clean = args.out_dir / "_audit_clean.jsonl"
    tmp_rej = args.out_dir / "_audit_rejected.jsonl"
    args.out_dir.mkdir(parents=True, exist_ok=True)

    summary = audit_file(
        args.raw_train,
        output_clean=tmp_clean,
        output_rejected=tmp_rej,
        extra_quarantine=stage_space,
        require_key_order=False,
        canonicalize_output=True,
    )

    # Deduplicate while preserving gold seeds first!
    seen_norms = set()
    final_rows = []
    for src in (args.gold_seeds, tmp_clean):
        for line in src.open("r", encoding="utf-8"):
            if not line.strip():
                continue
            row = json.loads(line)
            norm = normalize_text(row["messages"][0]["content"])
            if norm not in seen_norms:
                seen_norms.add(norm)
                final_rows.append(row)

    out_train = args.out_dir / "train.jsonl"
    with out_train.open("w", encoding="utf-8") as fh:
        for r in final_rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    shutil.copy2(args.test_set, args.out_dir / "test.jsonl")
    shutil.copy2(args.config, args.out_dir / "config.yaml")
    shutil.copy2(args.job_desc, args.out_dir / "job_description.json")

    # Remove temp files from upload directory so distil dataset create stays pristine
    rej_copy = args.out_dir.parent / f"{args.out_dir.name}_rejected.jsonl"
    shutil.move(str(tmp_rej), str(rej_copy))
    tmp_clean.unlink(missing_ok=True)

    # Final verification on out_train
    total_l, leaks = check_jsonl_file(out_train, extra_quarantine=stage_space)
    assert not leaks, f"Leakage found in purified train.jsonl: {leaks[:5]}"

    langs, urgs = Counter(), Counter()
    for r in final_rows:
        langs[detect_lang(r["messages"][0]["content"])] += 1
        urgs[json.loads(r["messages"][1]["content"])["urgency"]] += 1

    print(
        json.dumps(
            {
                "raw_total": summary["total"],
                "audit_kept": summary["kept"],
                "audit_rejected": summary["rejected"],
                "rejection_categories": summary["reason_counts"],
                "final_dedup_train_rows": len(final_rows),
                "leakage_violations": len(leaks),
                "languages": dict(sorted(langs.items())),
                "urgencies": dict(sorted(urgs.items())),
                "out_dir": str(args.out_dir),
                "rejected_log": str(rej_copy),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
