"""Live end-to-end Hub verification smoke test (chDB + Vonage HS256 + Verify v2 + live Gemini).

Runs against `hub.main:create_app` using FastAPI `TestClient` and an isolated temporary
chDB path so `state/chdb` is NEVER polluted.

Run directly:
    PYTHONPATH=/Users/ansorjonjuraev/pigeon ./hub/.venv/bin/python hub/tests/e2e_live_smoke.py

Or via pytest:
    PYTHONPATH=/Users/ansorjonjuraev/pigeon ./hub/.venv/bin/pytest -v hub/tests/e2e_live_smoke.py
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient

from hub.codec import GOLDEN_OLENA_PGN1, unpack_pgn1
from hub.gemini_brief import GeminiBriefService
from hub.main import create_app
from hub.vonage_client import VonageService


def _sign_vonage_jwt(raw_body: bytes, secret: str) -> str:
    payload_hash = hashlib.sha256(raw_body).hexdigest()
    claims = {
        "api_key": "pigeon-e2e-smoke",
        "iat": int(time.time()),
        "exp": int(time.time()) + 300,
        "payload_hash": payload_hash,
    }
    return jwt.encode(claims, secret, algorithm="HS256")


def run_e2e_live_smoke() -> dict[str, Any]:
    """Execute full live E2E verification and return timing + verified assertions."""
    if not os.environ.get("GEMINI_API_KEY"):
        raise RuntimeError("GEMINI_API_KEY must be set in environment for live E2E smoke test")

    t_start = time.perf_counter()
    timings_ms: dict[str, float] = {}

    olena = unpack_pgn1(GOLDEN_OLENA_PGN1)
    expected_hash = olena.packet_hash
    webhook_secret = "e2e-live-smoke-vonage-hs256-secret-key"
    responder_phone = "+491701234567"

    with tempfile.TemporaryDirectory(prefix="pigeon_e2e_smoke_") as tmp_dir:
        db_path = Path(tmp_dir) / "chdb"
        vonage = VonageService(
            signature_secret=webhook_secret,
            responder_allowlist=[responder_phone],
            session_secret="e2e-live-smoke-session-secret-key-32b",
        )
        gemini = GeminiBriefService()
        app = create_app(
            db_path=db_path,
            vonage_service=vonage,
            gemini_service=gemini,
            allow_dev_ingest=True,
            allow_dev_verify=True,
            pin_gemini_on_startup=True,
        )

        with TestClient(app) as client:
            # 1. Ingest Olena via audio channel
            t0 = time.perf_counter()
            r_audio = client.post(
                "/api/ingest",
                json={"pgn1_text": GOLDEN_OLENA_PGN1, "channel": "audio", "source_ref": "stage-mic"},
            )
            assert r_audio.status_code == 200, f"audio ingest failed: {r_audio.text}"
            audio_data = r_audio.json()["ingested"]
            assert audio_data["packet_hash"] == expected_hash
            assert audio_data["deduplicated"] is False
            assert audio_data["status"] == "open"
            timings_ms["ingest_audio"] = round((time.perf_counter() - t0) * 1000, 1)

            # 2. Ingest same Olena packet via signed HS256 JWT + SHA-256 payload_hash Vonage webhook
            t0 = time.perf_counter()
            sms_body = json.dumps(
                {"from": "491709990001", "text": f"HELP {GOLDEN_OLENA_PGN1}"}
            ).encode("utf-8")
            sms_jwt = _sign_vonage_jwt(sms_body, webhook_secret)
            r_sms = client.post(
                "/webhooks/vonage/inbound",
                content=sms_body,
                headers={"Authorization": f"Bearer {sms_jwt}", "Content-Type": "application/json"},
            )
            assert r_sms.status_code == 200, f"vonage webhook failed: {r_sms.text}"
            sms_data = r_sms.json()["ingested"]
            assert sms_data["packet_hash"] == expected_hash
            assert sms_data["channel"] == "vonage_sms"
            assert sms_data["deduplicated"] is True
            timings_ms["ingest_vonage_sms"] = round((time.perf_counter() - t0) * 1000, 1)

            # 3. Assert uniqExact(packet_hash) == 1 and total_arrivals == 2
            stats_2 = client.get("/api/stats").json()
            assert stats_2["unique_packets"] == 1, f"Expected 1 unique packet, got {stats_2}"
            assert stats_2["total_arrivals"] == 2, f"Expected 2 total arrivals, got {stats_2}"
            assert stats_2["duplicates_collapsed"] == 1

            # 4. Responder Verify v2 unlock + dispatch status update
            t0 = time.perf_counter()
            v_start = client.post("/api/verify/start", json={"phone": responder_phone})
            assert v_start.status_code == 200, f"verify start failed: {v_start.text}"
            req_id = v_start.json()["request_id"]
            dev_code = v_start.json()["dev_code"]

            v_check = client.post("/api/verify/check", json={"request_id": req_id, "code": dev_code})
            assert v_check.status_code == 200, f"verify check failed: {v_check.text}"
            token = v_check.json()["access_token"]
            auth_headers = {"Authorization": f"Bearer {token}"}

            q_unlocked = client.get("/api/queue", headers=auth_headers).json()
            assert q_unlocked["unlocked"] is True
            assert q_unlocked["packets"][0]["floor"] == 4

            r_disp = client.post(
                f"/api/packets/{expected_hash}/status",
                json={"status": "dispatched"},
                headers=auth_headers,
            )
            assert r_disp.status_code == 200, f"status update failed: {r_disp.text}"
            assert r_disp.json()["status"]["status"] == "dispatched"
            timings_ms["verify_and_dispatch"] = round((time.perf_counter() - t0) * 1000, 1)

            # 5. Send 3rd duplicate arrival via QR -> status MUST REMAIN dispatched (never open!)
            t0 = time.perf_counter()
            r_qr = client.post(
                "/api/ingest",
                json={"pgn1_text": GOLDEN_OLENA_PGN1, "channel": "qr", "source_ref": "aid-point-qr"},
            )
            assert r_qr.status_code == 200, f"qr ingest failed: {r_qr.text}"
            qr_data = r_qr.json()["ingested"]
            assert qr_data["deduplicated"] is True
            assert qr_data["status"] == "dispatched", f"Status regressed on duplicate QR: {qr_data}"

            stats_3 = client.get("/api/stats").json()
            assert stats_3["unique_packets"] == 1
            assert stats_3["total_arrivals"] == 3
            assert stats_3["by_status"]["dispatched"] == 1
            assert stats_3["by_status"]["open"] == 0
            timings_ms["duplicate_qr_status_preserved"] = round((time.perf_counter() - t0) * 1000, 1)

            # 6. Call POST /api/brief live against GEMINI_API_KEY & verify grounding gate
            t0 = time.perf_counter()
            r_brief = client.post("/api/brief", json={"limit": 25})
            assert r_brief.status_code == 200, f"live Gemini brief failed: {r_brief.text}"
            brief_resp = r_brief.json()
            timings_ms["gemini_live_brief"] = round((time.perf_counter() - t0) * 1000, 1)

            assert brief_resp["grounded"] is True
            assert "2.5" not in brief_resp["model"]
            assert brief_resp["model"] == "gemini-3.8-flash", f"Unexpected model: {brief_resp['model']}"
            assert expected_hash in brief_resp["verified_citations"], (
                f"Olena hash {expected_hash} missing from verified_citations: {brief_resp}"
            )
            cited_in_clusters = {
                h for c in brief_resp["brief"]["clusters"] for h in c.get("packet_hashes", [])
            }
            assert expected_hash in cited_in_clusters, (
                f"Olena hash {expected_hash} not cited in brief clusters: {brief_resp['brief']}"
            )

            health = client.get("/health").json()
            assert health["status"] == "ok"
            assert health["gemini"]["pinned_model"] == "gemini-3.8-flash"

    total_ms = round((time.perf_counter() - t_start) * 1000, 1)
    return {
        "ok": True,
        "packet_hash": expected_hash,
        "pinned_model": brief_resp["model"],
        "unique_packets": stats_3["unique_packets"],
        "total_arrivals": stats_3["total_arrivals"],
        "final_status": qr_data["status"],
        "verified_citations": brief_resp["verified_citations"],
        "brief_summary": brief_resp["brief"]["summary"],
        "timings_ms": timings_ms,
        "total_ms": total_ms,
    }


def test_e2e_live_smoke() -> None:
    if not os.environ.get("GEMINI_API_KEY"):
        pytest.skip("GEMINI_API_KEY not set")
    result = run_e2e_live_smoke()
    assert result["ok"] is True


if __name__ == "__main__":
    summary = run_e2e_live_smoke()
    print(json.dumps(summary, indent=2, ensure_ascii=False))
