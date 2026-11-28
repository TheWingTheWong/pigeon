"""Comprehensive pytest suite for PIGEON eval, leakage, audit, scoring, DS1 seeds, and stage space."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from eval.audit_data import audit_file, audit_row
from eval.check_leakage import (
    build_quarantine_corpus,
    char_ngrams,
    check_jsonl_file,
    check_text_leakage,
    normalize_text,
)
from eval.schema_utils import (
    TOP_LEVEL_KEYS,
    TOTAL_FIELDS,
    StrictJSONError,
    canonicalize_label,
    expand_to_39_fields,
    parse_strict_json,
    serialize_canonical_json,
    validate_clinical_and_urgency,
    validate_schema,
)
from eval.score import aggregate_scores, bootstrap_ci, mcnemar_exact_p, score_single

REPO_ROOT = Path(__file__).resolve().parent.parent


def _valid_label(**overrides):
    base = {
        "people": 4,
        "medical": {"infant": "yes", "insulin": "critical"},
        "hazards": {"cold": "yes"},
        "needs": {"heat": "yes", "medication": "critical"},
        "mobility": "needs_help",
        "floor": 4,
        "building_part": "unknown",
        "lift": "broken",
        "didnt_fit": False,
        "urgency": 3,
    }
    base.update(overrides)
    return base


def test_total_fields_is_39():
    assert TOTAL_FIELDS == 39
    flat = expand_to_39_fields(_valid_label())
    assert len(flat) == 39


def test_parse_strict_json_rejects_duplicates_fences_think():
    with pytest.raises(StrictJSONError):
        parse_strict_json('{"urgency": 1, "urgency": 2}')
    with pytest.raises(StrictJSONError):
        parse_strict_json('```json\n{"urgency": 1}\n```')
    with pytest.raises(StrictJSONError):
        parse_strict_json('<think>hmm</think>{"urgency": 1}')
    with pytest.raises(StrictJSONError):
        parse_strict_json("not json")


def test_canonical_key_order_urgency_last_and_sorted_subkeys():
    raw = {
        "urgency": 3,
        "needs": {"medication": "critical", "heat": "yes"},
        "hazards": {"cold": "yes"},
        "medical": {"insulin": "critical", "infant": "yes"},
        "people": 4,
        "mobility": "needs_help",
        "floor": 4,
        "building_part": "unknown",
        "lift": "broken",
        "didnt_fit": False,
    }
    s = serialize_canonical_json(raw)
    parsed = parse_strict_json(s)
    assert tuple(parsed.keys()) == TOP_LEVEL_KEYS
    assert list(parsed.keys())[-1] == "urgency"
    assert list(parsed["medical"].keys()) == ["infant", "insulin"]
    assert list(parsed["needs"].keys()) == ["heat", "medication"]
    assert validate_schema(parsed, require_key_order=True) == []


def test_schema_rejects_literal_unknown_and_booleans_as_ints():
    bad = _valid_label(medical={"insulin": "unknown"})
    errs = validate_schema(bad)
    assert any("unknown" in e for e in errs)

    bad_int = _valid_label(people=True)
    assert validate_schema(bad_int) != []

    bad_floor = _valid_label(floor=62)
    assert validate_schema(bad_floor) != []


def test_clinical_and_urgency_validation():
    # Insulin critical missing needs.medication=critical
    bad_ins = _valid_label(needs={"heat": "yes"})
    errs = validate_clinical_and_urgency(bad_ins)
    assert any("insulin" in e for e in errs)

    # Hypoglycemia -> insulin safety veto
    hypo_lbl = _valid_label(
        medical={"insulin": "critical"},
        needs={"medication": "critical"},
        didnt_fit=True,
        urgency=3,
    )
    errs = validate_clinical_and_urgency(hypo_lbl, message="My mum has low blood sugar and is shaking")
    assert any("SAFETY VETO" in e for e in errs)

    # E-wheelchair -> powered_device anti-pattern
    ew_lbl = {
        "people": 2,
        "medical": {"powered_device": "yes"},
        "hazards": {},
        "needs": {"power": "yes"},
        "mobility": "wheelchair",
        "floor": 5,
        "building_part": "unknown",
        "lift": "broken",
        "didnt_fit": False,
        "urgency": 1,
    }
    errs = validate_clinical_and_urgency(ew_lbl, message="Akku vom E-Rolli leer im 5. Stock")
    assert any("electric wheelchair" in e for e in errs)

    # Urgency 0 with cold hazard violates deterministic urgency table
    bad_checkin = {
        "people": 2,
        "medical": {},
        "hazards": {"cold": "yes"},
        "needs": {"heat": "yes", "information": "yes"},
        "mobility": "unknown",
        "floor": 0,
        "building_part": "unknown",
        "lift": "unknown",
        "didnt_fit": False,
        "urgency": 0,
    }
    errs = validate_clinical_and_urgency(bad_checkin)
    assert any("deterministic urgency table" in e for e in errs)


def test_leakage_blocks_quarantine_and_allows_rewritten_ar5():
    corpus = build_quarantine_corpus(REPO_ROOT / "stage" / "space.jsonl")
    q_norms = {k: normalize_text(v) for k, v in corpus.items()}
    q_grams = {k: char_ngrams(v, 5) for k, v in corpus.items()}

    # All 3 stage cards across floors 2..12 must be blocked
    for floor in (2, 4, 12):
        for card in ("pen_empty", "pen_full", "sugar_low"):
            text = corpus[f"stage_{card}_f{floor}"]
            assert check_text_leakage(text, q_grams, q_norms) != []

    # Verbatim en1, uk1, old ar5 clone, and ventilator/wheelchair contrast pair must be blocked
    for qid in ("uk1_draft", "en1_draft", "ar5_old_clone", "ventilator_wheelchair_en", "ventilator_wheelchair_de"):
        assert check_text_leakage(corpus[qid], q_grams, q_norms) != []

    # Cross-script Olena paraphrase must be blocked
    paraphrase = "Bitte helfen Sie, meine Mutter braucht Insulin, letzter Pen leer, Aufzug defekt, Apotheke zu, Baby friert."
    assert check_text_leakage(paraphrase, q_grams, q_norms) != []

    # Rewritten ar5 (father + Humalog vial + 6th floor front, no baby/lift) MUST pass!
    ar5_new = "أبي مريض بالسكري، قارورة الهومالوغ نفدت أمس ولا توجد أي صيدلية مفتوحة في الحي. الطابق السادس، المبنى الأمامي."
    assert check_text_leakage(ar5_new, q_grams, q_norms) == []


def test_scorer_metrics_safety_ci_and_mcnemar():
    gold = _valid_label()
    perfect = score_single(gold, serialize_canonical_json(gold))
    assert perfect["fixes_needed"] == 0
    assert perfect["complete"] is True
    assert perfect["strict_safety"] is True
    assert perfect["recalled_criticals"] == 2
    assert perfect["gold_criticals"] == 2

    # Invalid JSON -> 39 fixes needed, safety false
    bad = score_single(gold, "```json {}```")
    assert bad["fixes_needed"] == 39
    assert bad["complete"] is False
    assert bad["strict_safety"] is False

    # Hypoglycemia -> insulin veto in scorer
    hypo_gold = canonicalize_label(
        {
            "people": 4,
            "medical": {"infant": "yes"},
            "hazards": {"cold": "yes"},
            "needs": {"heat": "yes"},
            "mobility": "needs_help",
            "floor": 4,
            "building_part": "unknown",
            "lift": "broken",
            "didnt_fit": True,
            "urgency": 3,
        }
    )
    hypo_bad_pred = canonicalize_label({**hypo_gold, "medical": {"infant": "yes", "insulin": "yes"}})
    s_hypo = score_single(hypo_gold, hypo_bad_pred, message="Mum's blood sugar dropped, shaking", tag="hypoglycemia")
    assert s_hypo["strict_safety"] is False
    assert "hypoglycemia_insulin_veto" in s_hypo["safety_failures"]

    # Unknown <-> no flip fails strict safety and counts as invented fact
    flip_pred = canonicalize_label({**gold, "needs": {"food": "no", "heat": "yes", "medication": "critical"}})
    s_flip = score_single(gold, flip_pred)
    assert s_flip["fixes_needed"] == 1
    assert s_flip["invented_facts"] == 1
    assert s_flip["strict_safety"] is False

    # Aggregate + bootstrap CI + McNemar
    agg = aggregate_scores([perfect, s_flip], langs=["uk", "uk"], n_bootstrap=500)
    assert agg["complete_reports"] == "1/2"
    assert agg["strict_safety"] == "1/2"
    assert agg["boxes_she_must_fix"] == 0.5
    assert "uk" in agg["per_language"]

    lo, hi = bootstrap_ci([0.0, 0.0, 1.0, 1.0], n_resamples=1000)
    assert 0.0 <= lo <= 0.5 <= hi <= 1.0

    mc = mcnemar_exact_p([True] * 10, [False] * 10)
    assert mc["p_value"] < 0.005


def test_ds1_train_and_stage_space_integrity():
    ds1_train = REPO_ROOT / "distil" / "ds1" / "train.jsonl"
    stage_space = REPO_ROOT / "stage" / "space.jsonl"
    assert ds1_train.exists(), "Run python3 distil/build_ds1.py first"
    assert stage_space.exists(), "stage/space.jsonl missing"

    stage_rows = [json.loads(l) for l in stage_space.open("r", encoding="utf-8") if l.strip()]
    assert len(stage_rows) == 33
    assert all(r["native_uk_verified"] is False for r in stage_rows)
    assert all("немовля" in r["message"] for r in stage_rows)

    total, leaks = check_jsonl_file(ds1_train, extra_quarantine=stage_space)
    assert total == 28
    assert leaks == []

    summary = audit_file(ds1_train, extra_quarantine=stage_space, require_key_order=True)
    assert summary["total"] == 28
    assert summary["kept"] == 28
    assert summary["rejected"] == 0


def test_suite_d_sealed_integrity_and_quarantine():
    import hashlib
    from eval.baselines.keyword_rules import extract_keyword_rules
    from eval.eval_gemini import resolve_verified_gemini_model

    suite_d = REPO_ROOT / "eval" / "suite_d_sealed.jsonl"
    sha_file = REPO_ROOT / "eval" / "SUITE_D.sha256"
    assert suite_d.exists(), "Run eval/build_suite_d.py first"
    assert sha_file.exists(), "eval/SUITE_D.sha256 missing"

    rows = [json.loads(l) for l in suite_d.open("r", encoding="utf-8") if l.strip()]
    assert len(rows) == 40
    traps = {r["trap"] for r in rows}
    langs = {r["lang"] for r in rows}
    assert len(traps) == 8
    assert langs == {"de", "en", "uk", "tr", "ar"}
    assert len({(r["trap"], r["lang"]) for r in rows}) == 40

    # Verify SHA-256 matches sealed digest
    actual_sha = hashlib.sha256(suite_d.read_bytes()).hexdigest()
    recorded_sha = sha_file.read_text(encoding="utf-8").strip().split()[0]
    assert actual_sha == recorded_sha

    # Audit passes 40/40 (and 0 overlap with stage space / static quarantine)
    summary = audit_file(suite_d, extra_quarantine=REPO_ROOT / "stage" / "space.jsonl", require_key_order=True)
    assert summary["kept"] == 40
    assert summary["rejected"] == 0

    # Quarantine MUST block any Suite D message from leaking into training data!
    corpus = build_quarantine_corpus(include_suite_d=True)
    q_norms = {k: normalize_text(v) for k, v in corpus.items()}
    q_grams = {k: char_ngrams(v, 5) for k, v in corpus.items()}
    assert check_text_leakage(rows[0]["message"], q_grams, q_norms) != []

    # Keyword rules baseline produces strictly valid schema on DS1 seeds (NOT Suite D!)
    ds1_rows = [json.loads(l) for l in (REPO_ROOT / "distil" / "ds1" / "train.jsonl").open("r", encoding="utf-8") if l.strip()]
    for r in ds1_rows:
        msg = r["messages"][0]["content"]
        pred = extract_keyword_rules(msg)
        assert validate_schema(pred, require_key_order=True) == []

    # Gemini model resolver must reject forbidden gemini-2.5-flash
    class _FakeModel:
        def __init__(self, name):
            self.name = name

    class _FakeClient:
        class models:
            @staticmethod
            def list():
                return [_FakeModel("models/gemini-2.5-flash"), _FakeModel("models/gemini-3.8-flash")]

    with pytest.raises(ValueError, match="Forbidden"):
        resolve_verified_gemini_model(_FakeClient(), requested="gemini-2.5-flash")
    assert resolve_verified_gemini_model(_FakeClient()) == "gemini-3.8-flash"

