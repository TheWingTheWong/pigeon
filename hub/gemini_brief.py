"""Live-pinned Google Gemini CoordinatorBrief generator with hard Python grounding gate.

Key guarantees:
- Startup/lazy model verification against `client.models.list()`.
- NEVER uses `gemini-2.5-flash` (or any 2.5 model). Auto-selects the configured
  `GEMINI_MODEL` if valid & available, or the newest non-2.5 Flash model (e.g. `gemini-3.8-flash`).
- Consumes ONLY bounded, redacted ClickHouse rows (zero raw text, zero phone numbers,
  zero exact coordinates, zero exact floor).
- Hard grounding gate in Python: verifies EVERY `packet_hash` cited anywhere in the output
  belongs to the exact queried batch; rejects/retries on any unverified citation; NEVER
  mutates any packet record.
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

_VERSION_FLASH_RE = re.compile(r"^gemini-(\d+)\.(\d+)-flash$")
_HEX64_RE = re.compile(r"\b[0-9a-fA-F]{64}\b")
_FORBIDDEN_VERSION_TOKEN = "2.5"
_EXCLUDED_SUBSTRINGS = ("image", "lite", "omni", "embedding", "tts", "audio", "2.5")


class GeminiBriefError(RuntimeError):
    """Raised when Gemini model pinning or generation fails."""


class GroundingViolationError(GeminiBriefError):
    """Raised when Gemini cites an unverified packet_hash or violates brief constraints."""


class BriefCluster(BaseModel):
    label: str = Field(..., min_length=1, max_length=120)
    packet_hashes: list[str] = Field(..., min_length=1)
    action: str = Field(..., min_length=1, max_length=240)


class BriefFollowup(BaseModel):
    packet_hash: str = Field(..., min_length=64, max_length=64)
    lang: str = Field(..., min_length=2, max_length=12)
    sms_text: str = Field(..., min_length=1, max_length=69)


class CoordinatorBrief(BaseModel):
    summary: str = Field(..., min_length=1, max_length=800)
    clusters: list[BriefCluster] = Field(default_factory=list)
    followups: list[BriefFollowup] = Field(default_factory=list)


def _strip_models_prefix(name: str) -> str:
    return name[7:] if name.startswith("models/") else name


def _is_forbidden_model(model_name: str) -> bool:
    return _FORBIDDEN_VERSION_TOKEN in model_name.lower()


def resolve_gemini_model(
    client: Any,
    configured_model: str | None = None,
) -> str:
    """Verify and pin a live Gemini model against `client.models.list()`.

    Strictly forbids `gemini-2.5-flash` (and any `2.5` model).
    """
    available_raw = [getattr(m, "name", "") for m in client.models.list()]
    available = [_strip_models_prefix(n) for n in available_raw if n]
    available_set = set(available)

    preferred = (configured_model if configured_model is not None else os.environ.get("GEMINI_MODEL", "")).strip()
    if preferred:
        preferred = _strip_models_prefix(preferred)
        if _is_forbidden_model(preferred):
            logger.warning("Ignoring forbidden GEMINI_MODEL=%s (2.5 models are disallowed)", preferred)
        elif preferred in available_set:
            logger.info("Pinned configured Gemini model from models.list(): %s", preferred)
            return preferred
        else:
            logger.warning("Configured GEMINI_MODEL=%s not found in models.list(); auto-selecting newest Flash", preferred)

    # Auto-select newest non-2.5 Flash model (e.g. gemini-3.8-flash)
    candidates: list[tuple[tuple[int, int], str]] = []
    for name in available:
        lower = name.lower()
        if any(tok in lower for tok in _EXCLUDED_SUBSTRINGS):
            continue
        match = _VERSION_FLASH_RE.fullmatch(lower)
        if match:
            candidates.append(((int(match.group(1)), int(match.group(2))), name))

    if candidates:
        candidates.sort(key=lambda item: item[0], reverse=True)
        pinned = candidates[0][1]
        logger.info("Auto-pinned newest non-2.5 Flash model from models.list(): %s", pinned)
        return pinned

    # Fallback: any non-2.5 flash model (excluding image/embedding/tts/audio)
    fallback_candidates = sorted(
        [
            n
            for n in available
            if "flash" in n.lower()
            and not _is_forbidden_model(n)
            and not any(tok in n.lower() for tok in ("image", "embedding", "tts", "audio"))
        ],
        reverse=True,
    )
    if fallback_candidates:
        pinned = fallback_candidates[0]
        logger.info("Fallback-pinned non-2.5 Flash model from models.list(): %s", pinned)
        return pinned

    raise GeminiBriefError("No eligible non-2.5 Flash model found in client.models.list()")


def validate_and_ground_brief(
    brief: CoordinatorBrief,
    redacted_rows: list[dict[str, Any]],
) -> tuple[CoordinatorBrief, list[str]]:
    """Hard grounding gate: verify EVERY packet_hash cited anywhere exists in `redacted_rows`.

    Raises GroundingViolationError on any fabricated/unverified hash or >69-char followup SMS.
    Returns (validated_brief, sorted_verified_hashes).
    """
    valid_hashes = {str(row["packet_hash"]).strip().lower() for row in redacted_rows}
    didnt_fit_hashes = {
        str(row["packet_hash"]).strip().lower() for row in redacted_rows if row.get("didnt_fit")
    }
    verified_cited: set[str] = set()

    # 1. Check all cluster packet_hashes
    cleaned_clusters: list[BriefCluster] = []
    for cluster in brief.clusters:
        normalized_hashes: list[str] = []
        for ph in cluster.packet_hashes:
            h = ph.strip().lower()
            if h not in valid_hashes:
                raise GroundingViolationError(f"Unverified packet_hash in cluster '{cluster.label}': {ph!r}")
            normalized_hashes.append(h)
            verified_cited.add(h)
        # Also scan action text for any 64-hex hash literals
        for literal in _HEX64_RE.findall(cluster.action):
            if literal.lower() not in valid_hashes:
                raise GroundingViolationError(f"Unverified packet_hash in cluster action: {literal!r}")
            verified_cited.add(literal.lower())
        cleaned_clusters.append(
            BriefCluster(label=cluster.label.strip(), packet_hashes=normalized_hashes, action=cluster.action.strip())
        )

    # 2. Check summary text for any 64-hex hash literals
    for literal in _HEX64_RE.findall(brief.summary):
        if literal.lower() not in valid_hashes:
            raise GroundingViolationError(f"Unverified packet_hash in summary: {literal!r}")
        verified_cited.add(literal.lower())

    # 3. Check all followups (must exist in batch, must be <70 chars, and if didnt_fit rows exist must target them)
    cleaned_followups: list[BriefFollowup] = []
    for followup in brief.followups:
        h = followup.packet_hash.strip().lower()
        if h not in valid_hashes:
            raise GroundingViolationError(f"Unverified packet_hash in followup: {followup.packet_hash!r}")
        if didnt_fit_hashes and h not in didnt_fit_hashes:
            raise GroundingViolationError(f"Followup cites packet without didnt_fit=true: {h}")
        sms_text = followup.sms_text.strip()
        if len(sms_text) >= 70:
            raise GroundingViolationError(f"Followup SMS length {len(sms_text)} exceeds <70-char limit")
        for literal in _HEX64_RE.findall(sms_text):
            if literal.lower() not in valid_hashes:
                raise GroundingViolationError(f"Unverified packet_hash in followup SMS: {literal!r}")
        verified_cited.add(h)
        cleaned_followups.append(
            BriefFollowup(packet_hash=h, lang=followup.lang.strip().lower(), sms_text=sms_text)
        )

    validated = CoordinatorBrief(
        summary=brief.summary.strip(),
        clusters=cleaned_clusters,
        followups=cleaned_followups,
    )
    return validated, sorted(verified_cited)


def _build_prompt(redacted_rows: list[dict[str, Any]], retry_feedback: str | None = None) -> str:
    payload_json = json.dumps(redacted_rows, ensure_ascii=False, separators=(",", ":"))
    extra = f"\nPREVIOUS OUTPUT REJECTED: {retry_feedback}\nFix this strictly.\n" if retry_feedback else ""
    return (
        "You are an emergency blackout shift coordinator assistant for PIGEON.\n"
        "You receive ONLY redacted, structured 23-byte emergency telemetry rows (coarse ~500m grid cells, no names, no phones, no exact addresses).\n"
        "Tasks:\n"
        "1. Write `summary`: a concise, calm plain-language coordinator shift brief (<= 4 sentences, no exclamation marks) "
        "grouping logistical blockers across buildings (e.g., broken lifts on high floors, insulin/oxygen/power needs, cold/infants).\n"
        "2. Populate `clusters`: 1 to 5 actionable logistical clusters, each citing ONLY exact 64-character `packet_hash` values from the input JSON.\n"
        "3. Populate `followups`: ONLY for rows where `didnt_fit` is true, draft a single follow-up SMS strictly under 70 characters "
        "written in the row's `sender_lang` (fallback English if unknown), citing the row's exact 64-character `packet_hash` in the `packet_hash` field.\n"
        "   If no rows have `didnt_fit: true`, return an empty `followups` list.\n"
        "STRICT RULES:\n"
        "- NEVER invent, alter, or truncate any `packet_hash` in `packet_hashes` or `followups[].packet_hash`.\n"
        "- NEVER give clinical dosing instructions (only dispatch/supply logistics, e.g., 'bring insulin supply', never 'administer insulin').\n"
        "- NEVER invent facts not present in the input rows.\n"
        f"{extra}\n"
        f"INPUT_ROWS_JSON:\n{payload_json}"
    )


class GeminiBriefService:
    """Read-only Gemini coordinator brief service with live model pinning."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        configured_model: str | None = None,
        client: Any | None = None,
    ) -> None:
        self._api_key = (api_key if api_key is not None else os.environ.get("GEMINI_API_KEY", "")).strip()
        self._configured_model = configured_model
        self._client = client
        self._pinned_model: str | None = None

    @property
    def is_configured(self) -> bool:
        return bool(self._client is not None or self._api_key)

    @property
    def pinned_model(self) -> str | None:
        return self._pinned_model

    def _get_client(self) -> Any:
        if self._client is None:
            if not self._api_key:
                raise GeminiBriefError("GEMINI_API_KEY is not configured")
            self._client = genai.Client(api_key=self._api_key)
        return self._client

    def ensure_pinned_model(self) -> str:
        if self._pinned_model is None:
            client = self._get_client()
            self._pinned_model = resolve_gemini_model(client, configured_model=self._configured_model)
        return self._pinned_model

    def generate_brief(
        self,
        redacted_rows: list[dict[str, Any]],
        *,
        max_retries: int = 1,
    ) -> dict[str, Any]:
        """Generate and strictly ground-check a CoordinatorBrief from redacted rows."""
        if not redacted_rows:
            return {
                "model": self._pinned_model or "none",
                "grounded": True,
                "grounded_packet_count": 0,
                "verified_citations": [],
                "brief": CoordinatorBrief(
                    summary="No active packets in the blackout queue.",
                    clusters=[],
                    followups=[],
                ).model_dump(),
            }

        client = self._get_client()
        model_id = self.ensure_pinned_model()

        last_error: Exception | None = None
        retry_feedback: str | None = None

        for attempt in range(max_retries + 1):
            prompt = _build_prompt(redacted_rows, retry_feedback=retry_feedback)
            response = client.models.generate_content(
                model=model_id,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=CoordinatorBrief,
                    temperature=0.1,
                ),
            )
            raw_text = (getattr(response, "text", None) or "").strip()
            if not raw_text:
                last_error = GeminiBriefError("Gemini returned an empty response")
                retry_feedback = "Response was empty; return valid JSON matching schema."
                continue

            try:
                parsed = CoordinatorBrief.model_validate_json(raw_text)
                validated, verified_citations = validate_and_ground_brief(parsed, redacted_rows)
                return {
                    "model": model_id,
                    "grounded": True,
                    "grounded_packet_count": len(redacted_rows),
                    "verified_citations": verified_citations,
                    "brief": validated.model_dump(),
                }
            except GroundingViolationError as exc:
                logger.warning("Gemini brief grounding check failed (attempt %d): %s", attempt + 1, exc)
                last_error = exc
                retry_feedback = str(exc)
            except Exception as exc:
                logger.warning("Gemini brief JSON parse failed (attempt %d): %s", attempt + 1, exc)
                last_error = GeminiBriefError(f"Failed to parse CoordinatorBrief JSON: {exc}")
                retry_feedback = f"Invalid JSON schema: {exc}"

        if isinstance(last_error, GroundingViolationError):
            raise last_error
        raise GeminiBriefError(str(last_error or "Gemini brief generation failed"))
