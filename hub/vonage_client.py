"""Vonage Messages API (inbound SMS webhook + outbound ACK) & Verify v2 responder 2FA.

Security boundaries:
- Inbound webhook `/webhooks/vonage/inbound` ALWAYS verifies HS256 JWT signed with
  `VONAGE_SIGNATURE_SECRET` AND verifies SHA-256 `payload_hash` over raw request bytes
  using constant-time comparison (`hmac.compare_digest`). Fails closed if unconfigured.
- Verify v2 is strictly gated by `VONAGE_RESPONDER_ALLOWLIST` before any OTP is issued.
- Short-lived responder session tokens are HS256 JWTs signed with `HUB_SESSION_SECRET`
  (never hardcoded; ephemeral CSPRNG secret generated if unset).
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
import secrets
import time
from dataclasses import dataclass
from typing import Any

import httpx
import jwt

from hub.codec import PacketDecodeError, extract_pgn1_from_text

logger = logging.getLogger(__name__)

_PHONE_CLEAN_RE = re.compile(r"[^\d+]")
_E164_RE = re.compile(r"^\+[1-9]\d{6,14}$")

ACK_TEMPLATES: dict[str, str] = {
    "de": "PIGEON ACK {tag}: Meldung eingegangen. Hilfe wird koordiniert.",
    "en": "PIGEON ACK {tag}: Report received. Dispatch is coordinating.",
    "uk": "PIGEON ACK {tag}: Повідомлення отримано. Допомога координується.",
    "tr": "PIGEON ACK {tag}: Bildiriminiz alindi. Ekip yonlendiriliyor.",
    "ar": "PIGEON ACK {tag}: تم استلام البلاغ وجاري تنسيق المساعدة.",
}


class VonageError(Exception):
    """Base error for Vonage integration."""


class VonageConfigError(VonageError):
    """Raised when required Vonage configuration is missing."""


class VonageAuthError(VonageError):
    """Raised when webhook JWT, payload_hash, allowlist, OTP, or session token fails."""


class VonageForbiddenError(VonageAuthError):
    """Raised when a phone number is not on the responder allowlist."""


def normalize_e164(phone: str) -> str:
    """Normalize a phone number string to strict E.164 (`+<digits>`)."""
    if not isinstance(phone, str):
        raise VonageAuthError("Phone number must be a string")
    cleaned = _PHONE_CLEAN_RE.sub("", phone.strip())
    if cleaned.startswith("00"):
        cleaned = "+" + cleaned[2:]
    elif cleaned and not cleaned.startswith("+"):
        cleaned = "+" + cleaned
    if not _E164_RE.fullmatch(cleaned):
        raise VonageAuthError("Invalid E.164 phone number format")
    return cleaned


def verify_vonage_webhook(
    authorization_header: str | None,
    raw_body: bytes,
    signature_secret: str | None,
) -> dict[str, Any]:
    """Verify Vonage inbound webhook HS256 JWT + raw-body SHA-256 `payload_hash`.

    Fails closed if `signature_secret` is missing or empty.
    """
    if not signature_secret or not signature_secret.strip():
        raise VonageConfigError("VONAGE_SIGNATURE_SECRET is not configured")

    if not authorization_header:
        raise VonageAuthError("Missing Authorization header")

    parts = authorization_header.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise VonageAuthError("Authorization header must use Bearer scheme")

    token = parts[1].strip()
    try:
        claims = jwt.decode(
            token,
            signature_secret,
            algorithms=["HS256"],
            options={"require": ["payload_hash"], "verify_aud": False},
        )
    except jwt.PyJWTError as exc:
        raise VonageAuthError(f"Invalid Vonage webhook JWT: {exc}") from exc

    claimed_hash = str(claims.get("payload_hash", "")).strip().lower()
    expected_hash = hashlib.sha256(raw_body).hexdigest()
    if not hmac.compare_digest(claimed_hash, expected_hash):
        raise VonageAuthError("Vonage webhook payload_hash mismatch")

    return claims


def extract_inbound_sms(payload: dict[str, Any]) -> tuple[str, str | None]:
    """Extract (pgn1_text, sender_ref) from a Vonage Messages API or SMS webhook JSON."""
    if not isinstance(payload, dict):
        raise PacketDecodeError("Webhook payload must be a JSON object")

    text = payload.get("text")
    if not isinstance(text, str):
        message_obj = payload.get("message")
        if isinstance(message_obj, dict):
            content = message_obj.get("content")
            if isinstance(content, dict) and isinstance(content.get("text"), str):
                text = content["text"]
    if not isinstance(text, str) or not text.strip():
        raise PacketDecodeError("Inbound SMS payload contains no text field")

    pgn1_token = extract_pgn1_from_text(text)

    sender_raw = payload.get("from") or payload.get("msisdn")
    if isinstance(sender_raw, dict):
        sender_raw = sender_raw.get("number") or sender_raw.get("id")
    sender_ref = str(sender_raw).strip() if sender_raw else None
    return pgn1_token, sender_ref


@dataclass
class _PendingVerify:
    request_id: str
    phone: str
    expires_at: float
    mode: str  # "vonage" | "dev_local"
    dev_code: str | None = None


class VonageService:
    """Handles Vonage Verify v2 responder auth, responder session JWTs, and outbound ACK SMS."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        api_secret: str | None = None,
        signature_secret: str | None = None,
        sms_from: str | None = None,
        responder_allowlist: list[str] | None = None,
        session_secret: str | None = None,
        session_ttl_seconds: int = 1800,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.api_key = (api_key if api_key is not None else os.environ.get("VONAGE_API_KEY", "")).strip()
        self.api_secret = (api_secret if api_secret is not None else os.environ.get("VONAGE_API_SECRET", "")).strip()
        self.signature_secret = (
            signature_secret if signature_secret is not None else os.environ.get("VONAGE_SIGNATURE_SECRET", "")
        ).strip()
        self.sms_from = (sms_from if sms_from is not None else os.environ.get("VONAGE_SMS_FROM", "PIGEON")).strip()

        raw_allowlist = (
            responder_allowlist
            if responder_allowlist is not None
            else [p.strip() for p in os.environ.get("VONAGE_RESPONDER_ALLOWLIST", "").split(",") if p.strip()]
        )
        self.allowlist: list[str] = []
        for entry in raw_allowlist:
            try:
                self.allowlist.append(normalize_e164(entry))
            except VonageAuthError:
                logger.warning("Ignoring malformed phone in VONAGE_RESPONDER_ALLOWLIST")

        configured_session = (
            session_secret if session_secret is not None else os.environ.get("HUB_SESSION_SECRET", "")
        ).strip()
        if configured_session:
            self._session_secret = configured_session
        else:
            # Ephemeral CSPRNG secret — never hardcoded
            self._session_secret = secrets.token_hex(32)
            logger.info("HUB_SESSION_SECRET unset; using ephemeral process-local CSPRNG session secret")

        self.session_ttl_seconds = max(60, int(session_ttl_seconds))
        self._http = http_client
        self._pending: dict[str, _PendingVerify] = {}

    @property
    def has_webhook_secret(self) -> bool:
        return bool(self.signature_secret)

    @property
    def has_api_credentials(self) -> bool:
        return bool(self.api_key and self.api_secret)

    def _prune_pending(self) -> None:
        now = time.time()
        expired = [rid for rid, item in self._pending.items() if item.expires_at <= now]
        for rid in expired:
            del self._pending[rid]

    def is_allowlisted(self, phone: str) -> bool:
        normalized = normalize_e164(phone)
        return any(hmac.compare_digest(normalized, allowed) for allowed in self.allowlist)

    def responder_id_for_phone(self, phone: str) -> str:
        normalized = normalize_e164(phone)
        digest = hashlib.sha256(f"pigeon-responder:{normalized}".encode("utf-8")).hexdigest()[:12]
        return f"resp_{digest}"

    def start_verification(self, phone: str, *, allow_dev_local: bool = False) -> dict[str, Any]:
        """Start Verify v2 2FA strictly for an allowlisted responder phone number."""
        normalized = normalize_e164(phone)
        if not self.is_allowlisted(normalized):
            raise VonageForbiddenError("Phone number is not on the responder allowlist")

        self._prune_pending()
        expires_at = time.time() + 300.0

        if self.has_api_credentials:
            to_digits = normalized.lstrip("+")
            body = {
                "brand": "PIGEON Hub",
                "workflow": [{"channel": "sms", "to": to_digits}],
            }
            client = self._http or httpx.Client(timeout=15.0)
            close_after = self._http is None
            try:
                resp = client.post(
                    "https://api.nexmo.com/v2/verify",
                    auth=(self.api_key, self.api_secret),
                    json=body,
                )
            except httpx.HTTPError as exc:
                raise VonageError(f"Vonage Verify v2 request failed: {exc}") from exc
            finally:
                if close_after:
                    client.close()

            if resp.status_code not in (200, 202):
                raise VonageError(f"Vonage Verify v2 rejected start ({resp.status_code})")

            data = resp.json()
            request_id = str(data.get("request_id", "")).strip()
            if not request_id:
                raise VonageError("Vonage Verify v2 returned no request_id")

            self._pending[request_id] = _PendingVerify(
                request_id=request_id,
                phone=normalized,
                expires_at=expires_at,
                mode="vonage",
            )
            return {
                "request_id": request_id,
                "status": "pending",
                "mode": "vonage_verify_v2",
                "expires_in": 300,
            }

        if allow_dev_local:
            request_id = f"dev_{secrets.token_hex(12)}"
            dev_code = f"{secrets.randbelow(1_000_000):06d}"
            self._pending[request_id] = _PendingVerify(
                request_id=request_id,
                phone=normalized,
                expires_at=expires_at,
                mode="dev_local",
                dev_code=dev_code,
            )
            logger.info("Issued localhost-only dev Verify challenge %s for allowlisted responder", request_id)
            return {
                "request_id": request_id,
                "status": "pending",
                "mode": "dev_local",
                "dev_code": dev_code,
                "expires_in": 300,
            }

        raise VonageConfigError("Vonage Verify v2 credentials (VONAGE_API_KEY/VONAGE_API_SECRET) not configured")

    def check_verification(self, request_id: str, code: str) -> dict[str, Any]:
        """Verify OTP code and issue a short-lived signed responder JWT."""
        self._prune_pending()
        pending = self._pending.get(request_id.strip())
        if pending is None:
            raise VonageAuthError("Unknown or expired verification request_id")

        cleaned_code = code.strip()
        if not cleaned_code or len(cleaned_code) > 12:
            raise VonageAuthError("Invalid verification code format")

        if pending.mode == "dev_local":
            if not pending.dev_code or not hmac.compare_digest(cleaned_code, pending.dev_code):
                raise VonageAuthError("Invalid verification code")
        else:
            client = self._http or httpx.Client(timeout=15.0)
            close_after = self._http is None
            try:
                resp = client.post(
                    f"https://api.nexmo.com/v2/verify/{pending.request_id}",
                    auth=(self.api_key, self.api_secret),
                    json={"code": cleaned_code},
                )
            except httpx.HTTPError as exc:
                raise VonageError(f"Vonage Verify v2 check failed: {exc}") from exc
            finally:
                if close_after:
                    client.close()

            if resp.status_code != 200:
                raise VonageAuthError(f"Vonage Verify v2 rejected code ({resp.status_code})")

        # Consume single-use verification challenge
        del self._pending[pending.request_id]

        responder_id = self.responder_id_for_phone(pending.phone)
        token = self.issue_responder_token(responder_id)
        return {
            "verified": True,
            "responder_id": responder_id,
            "access_token": token,
            "token_type": "bearer",
            "expires_in": self.session_ttl_seconds,
        }

    def issue_responder_token(self, responder_id: str) -> str:
        now = int(time.time())
        payload = {
            "sub": responder_id,
            "role": "responder",
            "scope": "unlock_pii",
            "iat": now,
            "exp": now + self.session_ttl_seconds,
        }
        return jwt.encode(payload, self._session_secret, algorithm="HS256")

    def verify_responder_token(self, authorization_header: str | None) -> dict[str, Any]:
        if not authorization_header:
            raise VonageAuthError("Missing Authorization header")
        parts = authorization_header.strip().split(" ", 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
            raise VonageAuthError("Invalid Bearer token format")
        try:
            claims = jwt.decode(
                parts[1].strip(),
                self._session_secret,
                algorithms=["HS256"],
                options={"require": ["sub", "role", "scope", "exp"]},
            )
        except jwt.PyJWTError as exc:
            raise VonageAuthError(f"Invalid or expired responder token: {exc}") from exc

        if claims.get("role") != "responder" or claims.get("scope") != "unlock_pii":
            raise VonageAuthError("Insufficient responder token scope")
        return {
            "responder_id": str(claims["sub"]),
            "role": "responder",
            "scope": "unlock_pii",
        }

    def send_demo_ack_sms(self, to_phone: str, packet_hash: str, sender_lang: str = "en") -> dict[str, Any]:
        """Send an optional short outbound ACK SMS via Vonage Messages API when callback==1."""
        normalized = normalize_e164(to_phone)
        if not self.has_api_credentials:
            raise VonageConfigError("Vonage API credentials not configured for outbound ACK SMS")

        template = ACK_TEMPLATES.get(sender_lang, ACK_TEMPLATES["en"])
        tag = packet_hash[:8].upper()
        body = {
            "message_type": "text",
            "text": template.format(tag=tag),
            "to": normalized.lstrip("+"),
            "from": self.sms_from,
            "channel": "sms",
        }

        client = self._http or httpx.Client(timeout=15.0)
        close_after = self._http is None
        try:
            resp = client.post(
                "https://api.nexmo.com/v1/messages",
                auth=(self.api_key, self.api_secret),
                json=body,
            )
        except httpx.HTTPError as exc:
            raise VonageError(f"Vonage Messages API request failed: {exc}") from exc
        finally:
            if close_after:
                client.close()

        if resp.status_code not in (200, 202):
            raise VonageError(f"Vonage Messages API rejected ACK ({resp.status_code})")

        data = resp.json()
        return {
            "sent": True,
            "message_uuid": data.get("message_uuid"),
            "tag": tag,
            "lang": sender_lang,
        }
