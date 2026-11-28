"""Leakage & quarantine checker for PIGEON training and synthetic datasets (EVAL.md §2.1).

Blocks:
- Verbatim uk1, en1, and old ar5 Olena clone
- All 3 v3.0 stage cards (Pen empty, Pen full, Sugar low) across floors 2..12 (33 texts)
- Ventilator / wheelchair contrast pair templates
- Normalized character 5-gram Jaccard >= 0.35 against any quarantined text
- Cross-script Olena/insulin scenario clone heuristic
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Dict, Iterable, List, Set, Tuple

JACCARD_THRESHOLD = 0.35

# Verbatim quarantined source texts
QUARANTINED_STATIC: Dict[str, str] = {
    "uk1_draft": (
        "Допоможіть, будь ласка. Мама на інсуліні, остання ручка порожня, а аптека не працює і нової не дістати. "
        "4 поверх, ліфт не працює, вона не може ходити сходами. Нас четверо, малюк мерзне."
    ),
    "en1_draft": (
        "pls help my mum is on insulin and her last pen is empty, the pharmacy is closed and we cant get a new one. "
        "4th floor, lift dead, she cant do stairs. theres four of us incl the baby and hes cold"
    ),
    "ar5_old_clone": (
        "أمي مصابة بالسكري وتأخذ الأنسولين، وقد نفد آخر قلم أنسولين والصيدلية مغلقة منذ أربعة أيام. "
        "الطابق الثالث، المبنى الخلفي."
    ),
    "ventilator_wheelchair_en": (
        "Wait no, it's not a ventilator, it's just his electric wheelchair battery that is dead on the 4th floor, "
        "lift is broken, two of us."
    ),
    "ventilator_wheelchair_de": (
        "Moment nein, kein Beatmungsgerät, nur der Akku vom E-Rolli ist leer im 4. Stock, "
        "Aufzug kaputt, wir sind zu zweit."
    ),
    "wheelchair_ventilator_en": (
        "Wait no, not his wheelchair — his home ventilator backup battery is down to 1 hour on the 4th floor, "
        "lift is broken, two of us."
    ),
    "wheelchair_ventilator_de": (
        "Moment nein, nicht der Rollstuhl — der Akku vom Beatmungsgerät hält nur noch eine Stunde im 4. Stock, "
        "Aufzug kaputt, wir sind zu zweit."
    ),
}

STAGE_CARD_TEMPLATES: Dict[str, str] = {
    "pen_empty": (
        "Допоможіть, будь ласка. Мама на інсуліні, остання ручка порожня, а аптека не працює і нової не дістати. "
        "{floor} поверх, ліфт не працює, вона не може ходити сходами. Нас четверо, немовля мерзне."
    ),
    "pen_full": (
        "Мама на інсуліні, але ручок вистачає, ліки не потрібні. "
        "{floor} поверх, ліфт не працює, вона не може ходити сходами. Нас четверо, у квартирі холодно, немовля мерзне."
    ),
    "sugar_low": (
        "Допоможіть, будь ласка. У мами різко впав цукор у крові, вона тремтить і пітніє, потрібне солодке. "
        "{floor} поверх, ліфт не працює, вона не може ходити сходами. Нас четверо, немовля мерзне."
    ),
}


DEFAULT_SUITE_D_PATH = Path(__file__).resolve().parent / "suite_d_sealed.jsonl"


def build_quarantine_corpus(
    extra_jsonl: Path | None = None,
    include_suite_d: bool = True,
) -> Dict[str, str]:
    corpus: Dict[str, str] = dict(QUARANTINED_STATIC)
    for card_id, tmpl in STAGE_CARD_TEMPLATES.items():
        for floor in range(2, 13):
            corpus[f"stage_{card_id}_f{floor}"] = tmpl.format(floor=floor)
    paths: List[Path] = []
    if include_suite_d and DEFAULT_SUITE_D_PATH.exists():
        paths.append(DEFAULT_SUITE_D_PATH)
    if extra_jsonl and extra_jsonl.exists():
        paths.append(extra_jsonl)
    for p in paths:
        with p.open("r", encoding="utf-8") as fh:
            for idx, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                text = row.get("message") or row.get("uk_text") or ""
                if text:
                    corpus[row.get("id", f"{p.stem}_{idx}")] = text
    return corpus


_NON_WORD_RE = re.compile(r"[^\w]+", re.UNICODE)


def normalize_text(text: str) -> str:
    norm = unicodedata.normalize("NFKC", text).lower()
    norm = _NON_WORD_RE.sub(" ", norm).strip()
    return re.sub(r"\s+", " ", norm)


def char_ngrams(text: str, n: int = 5) -> Set[str]:
    norm = normalize_text(text)
    if len(norm) < n:
        return {norm} if norm else set()
    return {norm[i : i + n] for i in range(len(norm) - n + 1)}


def jaccard_5gram(a: str, b: str) -> float:
    sa = char_ngrams(a, 5)
    sb = char_ngrams(b, 5)
    if not sa or not sb:
        return 0.0
    union = len(sa | sb)
    return len(sa & sb) / union if union else 0.0


# Cross-script Olena clone heuristic: detects translations/paraphrases of Olena's exact multi-fact bundle
# (mother + insulin pen empty + closed pharmacy + broken lift/stairs + baby/four people)
_MOTHER_RE = re.compile(
    r"(?:\bmum\b|\bmom\b|\bmother\b|\bmama\b|\bmutter\b|\bмама\b|\bмами\b|\bannem\b|أمي|والدتي)",
    re.IGNORECASE,
)
_INSULIN_PEN_RE = re.compile(
    r"(?:insul\w*.*(?:pen|ручк|kalem|قلم|empty|порожн|leer|boş|نفد)|(?:pen|ручк|kalem|قلم).*insul\w*|أنسولين.*قلم|قلم.*أنسولين)",
    re.IGNORECASE,
)
_BABY_RE = re.compile(
    r"(?:\bbaby\b|\binfant\b|\bsäugling\b|малюк|немовля|bebek|bebeğ|رضيع|طفل)",
    re.IGNORECASE,
)
_LIFT_STAIRS_RE = re.compile(
    r"(?:\blift\b|\belevator\b|\baufzug\b|ліфт|сходами|stairs|trepp|asansör|المصعد)",
    re.IGNORECASE,
)
_PHARMACY_RE = re.compile(
    r"(?:pharmac|apothek|аптек|eczane|صيدلي)",
    re.IGNORECASE,
)
_OLENA_NAME_RE = re.compile(r"(?:\bolena\b|олена|олени|олєна)", re.IGNORECASE)


def check_cross_script_olena(text: str) -> str | None:
    """Flag cross-script clones of the Olena stage scenario."""
    if _OLENA_NAME_RE.search(text):
        return "Mentions quarantined stage persona 'Olena'"
    has_mother = bool(_MOTHER_RE.search(text))
    has_insulin_pen = bool(_INSULIN_PEN_RE.search(text))
    has_baby = bool(_BABY_RE.search(text))
    has_lift = bool(_LIFT_STAIRS_RE.search(text))
    has_pharm = bool(_PHARMACY_RE.search(text))
    # Olena clone = mother + insulin pen/empty + (baby OR (pharmacy AND lift))
    if has_mother and has_insulin_pen and (has_baby or (has_pharm and has_lift)):
        return "Cross-script Olena insulin-pen scenario clone detected"
    return None


def check_text_leakage(
    text: str,
    quarantine_ngrams: Dict[str, Set[str]],
    quarantine_norms: Dict[str, str],
    threshold: float = JACCARD_THRESHOLD,
) -> List[str]:
    reasons: List[str] = []
    norm = normalize_text(text)
    grams = char_ngrams(text, 5)

    cross_reason = check_cross_script_olena(text)
    if cross_reason:
        reasons.append(cross_reason)

    best_id = None
    best_score = 0.0
    for qid, qnorm in quarantine_norms.items():
        if norm == qnorm:
            reasons.append(f"Verbatim match with quarantined item '{qid}'")
            return reasons
        qgrams = quarantine_ngrams[qid]
        if not grams or not qgrams:
            continue
        score = len(grams & qgrams) / len(grams | qgrams)
        if score > best_score:
            best_score = score
            best_id = qid

    if best_id is not None and best_score >= threshold:
        reasons.append(f"Char-5-gram Jaccard {best_score:.3f} >= {threshold:.2f} with quarantined '{best_id}'")
    return reasons


def extract_user_text(row: Dict) -> str:
    if "message" in row and isinstance(row["message"], str):
        return row["message"]
    if "messages" in row and isinstance(row["messages"], list):
        for msg in row["messages"]:
            if isinstance(msg, dict) and msg.get("role") == "user":
                return str(msg.get("content", ""))
    return ""


def check_jsonl_file(
    path: Path,
    extra_quarantine: Path | None = None,
    threshold: float = JACCARD_THRESHOLD,
    include_suite_d: bool = True,
) -> Tuple[int, List[Dict]]:
    is_suite_d = path.resolve() == DEFAULT_SUITE_D_PATH.resolve()
    corpus = build_quarantine_corpus(extra_quarantine, include_suite_d=include_suite_d and not is_suite_d)
    q_norms = {k: normalize_text(v) for k, v in corpus.items()}
    q_grams = {k: char_ngrams(v, 5) for k, v in corpus.items()}

    total = 0
    violations: List[Dict] = []
    with path.open("r", encoding="utf-8") as fh:
        for idx, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            total += 1
            row = json.loads(line)
            text = extract_user_text(row)
            reasons = check_text_leakage(text, q_grams, q_norms, threshold=threshold)
            if reasons:
                violations.append(
                    {
                        "line": idx,
                        "id": row.get("id", f"line_{idx}"),
                        "reasons": reasons,
                        "text_preview": text[:120],
                    }
                )
    return total, violations


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check JSONL file for quarantine/stage leakage.")
    parser.add_argument("input_jsonl", type=Path, help="Path to train/synthetic JSONL file")
    parser.add_argument("--extra-quarantine", type=Path, default=None, help="Optional extra JSONL (e.g. stage/space.jsonl)")
    parser.add_argument("--threshold", type=float, default=JACCARD_THRESHOLD)
    args = parser.parse_args(argv)

    total, violations = check_jsonl_file(args.input_jsonl, args.extra_quarantine, args.threshold)
    print(f"Checked {total} rows in {args.input_jsonl}: {len(violations)} leakage violation(s).")
    for v in violations[:20]:
        print(f"  [LEAK] line {v['line']} ({v['id']}): {'; '.join(v['reasons'])} | {v['text_preview']!r}")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
