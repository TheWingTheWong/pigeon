"""Unit tests for hub.gemini_brief (model pinning + hard Python grounding gate)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from hub.gemini_brief import (
    BriefCluster,
    BriefFollowup,
    CoordinatorBrief,
    GeminiBriefService,
    GroundingViolationError,
    resolve_gemini_model,
    validate_and_ground_brief,
)

HASH_A = "a" * 64
HASH_B = "b" * 64
FABRICATED_HASH = "f" * 64


class _MockModelsAPI:
    def __init__(self, model_names: list[str], responses: list[str] | None = None) -> None:
        self._model_names = model_names
        self._responses = list(responses or [])
        self.calls = 0

    def list(self):
        return [SimpleNamespace(name=n) for n in self._model_names]

    def generate_content(self, **_kwargs):
        self.calls += 1
        text = self._responses.pop(0) if self._responses else ""
        return SimpleNamespace(text=text)


class _MockClient:
    def __init__(self, model_names: list[str], responses: list[str] | None = None) -> None:
        self.models = _MockModelsAPI(model_names, responses)


SAMPLE_ROWS = [
    {
        "packet_hash": HASH_A,
        "urgency": 3,
        "triage_score": 50202,
        "status": "open",
        "grid_cell": "52.465,13.321",
        "people": 4,
        "people_plus": False,
        "medical_flagged": {"insulin": "critical", "infant": "yes"},
        "hazards_flagged": {"cold": "yes"},
        "needs_flagged": {"heat": "yes", "medication": "critical"},
        "mobility": "needs_help",
        "lift": "broken",
        "floor_high_risk": True,
        "didnt_fit": False,
        "sender_lang": "uk",
        "callback": False,
        "channels": ["vonage_sms"],
        "arrival_count": 1,
    },
    {
        "packet_hash": HASH_B,
        "urgency": 2,
        "triage_score": 33000,
        "status": "open",
        "grid_cell": "52.465,13.321",
        "people": 2,
        "people_plus": False,
        "medical_flagged": {"oxygen": "critical"},
        "hazards_flagged": {"cold": "yes"},
        "needs_flagged": {"power": "critical"},
        "mobility": "wheelchair",
        "lift": "broken",
        "floor_high_risk": True,
        "didnt_fit": True,
        "sender_lang": "de",
        "callback": True,
        "channels": ["audio"],
        "arrival_count": 1,
    },
]


def test_resolve_gemini_model_never_uses_2_5_flash() -> None:
    client = _MockClient(
        [
            "models/gemini-2.5-flash",
            "models/gemini-3.5-flash",
            "models/gemini-3.7-flash",
            "models/gemini-3.8-flash",
            "models/gemini-3.1-flash-image",
        ]
    )
    # Even if someone configures gemini-2.5-flash, it MUST be rejected in favor of newest non-2.5 Flash
    pinned = resolve_gemini_model(client, configured_model="gemini-2.5-flash")
    assert pinned == "gemini-3.8-flash"
    assert "2.5" not in pinned

    # Explicit valid non-2.5 configured model is honored
    pinned_explicit = resolve_gemini_model(client, configured_model="gemini-3.7-flash")
    assert pinned_explicit == "gemini-3.7-flash"


def test_grounding_gate_accepts_valid_and_rejects_fabricated_hashes() -> None:
    valid_brief = CoordinatorBrief(
        summary="Grid 52.465,13.321 has two high-floor broken-lift cases needing insulin and oxygen power.",
        clusters=[
            BriefCluster(
                label="Broken lifts + medical supplies",
                packet_hashes=[HASH_A, HASH_B],
                action="Dispatch stair-carry team with insulin supply and portable oxygen power.",
            )
        ],
        followups=[
            BriefFollowup(
                packet_hash=HASH_B,
                lang="de",
                sms_text="PIGEON Rueckfrage: Welche Details fehlen? Bitte kurz antworten.",
            )
        ],
    )
    validated, verified_hashes = validate_and_ground_brief(valid_brief, SAMPLE_ROWS)
    assert verified_hashes == sorted([HASH_A, HASH_B])
    assert len(validated.followups) == 1

    # Fabricated hash in cluster MUST raise GroundingViolationError
    bad_cluster = CoordinatorBrief(
        summary="Shift summary.",
        clusters=[
            BriefCluster(
                label="Hallucinated",
                packet_hashes=[HASH_A, FABRICATED_HASH],
                action="Dispatch team.",
            )
        ],
        followups=[],
    )
    with pytest.raises(GroundingViolationError, match="Unverified packet_hash"):
        validate_and_ground_brief(bad_cluster, SAMPLE_ROWS)

    # Fabricated hash in followup MUST raise GroundingViolationError
    bad_followup = CoordinatorBrief(
        summary="Shift summary.",
        clusters=[BriefCluster(label="Ok", packet_hashes=[HASH_A], action="Go.")],
        followups=[
            BriefFollowup(packet_hash=FABRICATED_HASH, lang="de", sms_text="Bitte Details senden.")
        ],
    )
    with pytest.raises(GroundingViolationError, match="Unverified packet_hash"):
        validate_and_ground_brief(bad_followup, SAMPLE_ROWS)

    # Fabricated 64-hex hash inside summary text MUST raise GroundingViolationError
    bad_summary = CoordinatorBrief(
        summary=f"Check packet {FABRICATED_HASH} immediately.",
        clusters=[BriefCluster(label="Ok", packet_hashes=[HASH_A], action="Go.")],
        followups=[],
    )
    with pytest.raises(GroundingViolationError, match="Unverified packet_hash"):
        validate_and_ground_brief(bad_summary, SAMPLE_ROWS)


def test_gemini_service_retries_once_on_grounding_violation() -> None:
    bad_json = json.dumps(
        {
            "summary": "Initial brief.",
            "clusters": [{"label": "Bad", "packet_hashes": [FABRICATED_HASH], "action": "Go."}],
            "followups": [],
        }
    )
    good_json = json.dumps(
        {
            "summary": "Two high-floor broken-lift reports in grid 52.465,13.321.",
            "clusters": [{"label": "Broken lift cluster", "packet_hashes": [HASH_A, HASH_B], "action": "Send carry team."}],
            "followups": [{"packet_hash": HASH_B, "lang": "de", "sms_text": "PIGEON: Bitte fehlende Details kurz senden."}],
        }
    )
    client = _MockClient(["models/gemini-3.8-flash"], responses=[bad_json, good_json])
    svc = GeminiBriefService(client=client)
    result = svc.generate_brief(SAMPLE_ROWS, max_retries=1)
    assert client.models.calls == 2
    assert result["model"] == "gemini-3.8-flash"
    assert result["grounded"] is True
    assert result["verified_citations"] == sorted([HASH_A, HASH_B])
