"""Tests for Vonage HS256+payload_hash webhook, Verify v2 allowlist, and FastAPI Hub routes."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import jwt
from fastapi.testclient import TestClient

from hub.codec import GOLDEN_OLENA_PGN1
from hub.main import create_app
from hub.vonage_client import VonageService


def _sign_vonage_jwt(raw_body: bytes, secret: str) -> str:
    payload_hash = hashlib.sha256(raw_body).hexdigest()
    claims = {
        "api_key": "test-key",
        "iat": int(time.time()),
        "exp": int(time.time()) + 300,
        "payload_hash": payload_hash,
    }
    return jwt.encode(claims, secret, algorithm="HS256")


def test_vonage_webhook_jwt_and_payload_hash_verification(tmp_path: Path) -> None:
    secret = "super-secret-vonage-webhook-signing-key-32bytes"
    vonage = VonageService(
        signature_secret=secret,
        responder_allowlist=["+491701234567"],
        session_secret="test-session-secret-32bytes-long!",
    )
    app = create_app(
        db_path=tmp_path / "chdb",
        vonage_service=vonage,
        allow_dev_ingest=True,
        allow_dev_verify=True,
        pin_gemini_on_startup=False,
    )

    with TestClient(app) as client:
        sms_payload = {"from": "491709876543", "text": f"SOS {GOLDEN_OLENA_PGN1}"}
        raw_body = json.dumps(sms_payload).encode("utf-8")
        valid_jwt = _sign_vonage_jwt(raw_body, secret)

        # 1. Missing Authorization header -> 401
        resp_no_auth = client.post("/webhooks/vonage/inbound", content=raw_body)
        assert resp_no_auth.status_code == 401

        # 2. Wrong signing secret -> 401
        wrong_jwt = _sign_vonage_jwt(raw_body, "wrong-secret-key-0000000000000000")
        resp_wrong = client.post(
            "/webhooks/vonage/inbound",
            content=raw_body,
            headers={"Authorization": f"Bearer {wrong_jwt}", "Content-Type": "application/json"},
        )
        assert resp_wrong.status_code == 401

        # 3. Tampered body (valid JWT for original body, 1 byte modified in sent body) -> 401
        tampered_body = raw_body + b" "
        resp_tampered = client.post(
            "/webhooks/vonage/inbound",
            content=tampered_body,
            headers={"Authorization": f"Bearer {valid_jwt}", "Content-Type": "application/json"},
        )
        assert resp_tampered.status_code == 401

        # 4. Valid HS256 JWT + matching SHA-256 payload_hash -> 200
        resp_ok = client.post(
            "/webhooks/vonage/inbound",
            content=raw_body,
            headers={"Authorization": f"Bearer {valid_jwt}", "Content-Type": "application/json"},
        )
        assert resp_ok.status_code == 200
        data = resp_ok.json()
        assert data["ok"] is True
        assert data["ingested"]["channel"] == "vonage_sms"
        assert data["ingested"]["deduplicated"] is False


def test_vonage_webhook_fails_closed_when_secret_unset(tmp_path: Path) -> None:
    vonage = VonageService(signature_secret="", responder_allowlist=[])
    app = create_app(
        db_path=tmp_path / "chdb",
        vonage_service=vonage,
        pin_gemini_on_startup=False,
    )
    with TestClient(app) as client:
        resp = client.post("/webhooks/vonage/inbound", json={"text": GOLDEN_OLENA_PGN1})
        assert resp.status_code == 503


def test_verify_v2_allowlist_unlock_and_dispatch_lifecycle(tmp_path: Path) -> None:
    secret = "webhook-secret-for-lifecycle-test-123456"
    vonage = VonageService(
        signature_secret=secret,
        responder_allowlist=["+491701234567"],
        session_secret="session-secret-for-lifecycle-test-123456",
    )
    app = create_app(
        db_path=tmp_path / "chdb",
        vonage_service=vonage,
        allow_dev_ingest=True,
        allow_dev_verify=True,
        pin_gemini_on_startup=False,
    )

    with TestClient(app) as client:
        # Ingest Olena via local audio channel
        ing = client.post("/api/ingest", json={"pgn1_text": GOLDEN_OLENA_PGN1, "channel": "audio"})
        assert ing.status_code == 200
        pkt_hash = ing.json()["ingested"]["packet_hash"]

        # Queue is redacted before Verify v2 unlock
        q_locked = client.get("/api/queue").json()
        assert q_locked["unlocked"] is False
        assert q_locked["packets"][0]["floor"] is None
        assert q_locked["packets"][0]["lat"] is None

        # Unauthenticated status change rejected
        st_unauth = client.post(f"/api/packets/{pkt_hash}/status", json={"status": "dispatched"})
        assert st_unauth.status_code == 401

        # Non-allowlisted phone rejected immediately (403)
        start_denied = client.post("/api/verify/start", json={"phone": "+491709999999"})
        assert start_denied.status_code == 403

        # Allowlisted responder starts dev-local Verify challenge
        start_ok = client.post("/api/verify/start", json={"phone": "+49 170 123-4567"})
        assert start_ok.status_code == 200
        req_id = start_ok.json()["request_id"]
        dev_code = start_ok.json()["dev_code"]

        # Wrong OTP rejected (401)
        bad_otp = client.post("/api/verify/check", json={"request_id": req_id, "code": "999999"})
        assert bad_otp.status_code == 401

        # Correct OTP issues signed responder bearer token
        good_otp = client.post("/api/verify/check", json={"request_id": req_id, "code": dev_code})
        assert good_otp.status_code == 200
        token = good_otp.json()["access_token"]

        # Single-use OTP cannot be replayed
        replay = client.post("/api/verify/check", json={"request_id": req_id, "code": dev_code})
        assert replay.status_code == 401

        # Unlocked queue reveals exact floor & GPS
        auth_headers = {"Authorization": f"Bearer {token}"}
        q_unlocked = client.get("/api/queue", headers=auth_headers).json()
        assert q_unlocked["unlocked"] is True
        assert q_unlocked["packets"][0]["floor"] == 4
        assert q_unlocked["packets"][0]["lat"] is not None

        # Responder marks packet dispatched
        st_ok = client.post(
            f"/api/packets/{pkt_hash}/status",
            json={"status": "dispatched"},
            headers=auth_headers,
        )
        assert st_ok.status_code == 200
        assert st_ok.json()["status"]["status"] == "dispatched"

        # Duplicate arrives via Vonage SMS webhook -> status MUST remain dispatched!
        raw_sms = json.dumps({"from": "491700001111", "text": GOLDEN_OLENA_PGN1}).encode("utf-8")
        sms_jwt = _sign_vonage_jwt(raw_sms, secret)
        dup_resp = client.post(
            "/webhooks/vonage/inbound",
            content=raw_sms,
            headers={"Authorization": f"Bearer {sms_jwt}", "Content-Type": "application/json"},
        )
        assert dup_resp.status_code == 200
        assert dup_resp.json()["ingested"]["deduplicated"] is True
        assert dup_resp.json()["ingested"]["status"] == "dispatched"

        # Health endpoint + security headers check
        health = client.get("/health")
        assert health.status_code == 200
        assert health.headers["x-content-type-options"] == "nosniff"
        assert health.headers["referrer-policy"] == "no-referrer"
        assert "script-src 'self';" in health.headers["content-security-policy"]
        assert "'unsafe-inline'" not in health.headers["content-security-policy"].split("script-src")[1].split(";")[0]
        assert health.json()["chdb"]["unique_packets"] == 1
        assert health.json()["chdb"]["total_arrivals"] == 2

        # Dashboard HTML + external script must have zero innerHTML and zero inline onclick handlers
        dash = client.get("/")
        assert dash.status_code == 200
        assert 'src="/static/app.js"' in dash.text
        assert "innerHTML" not in dash.text
        assert "onclick=" not in dash.text

        js_resp = client.get("/static/app.js")
        assert js_resp.status_code == 200
        assert "application/javascript" in js_resp.headers["content-type"]
        assert "innerHTML" not in js_resp.text
        assert "onclick=" not in js_resp.text
