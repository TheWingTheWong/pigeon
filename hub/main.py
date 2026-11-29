"""Single-worker FastAPI Dispatch Hub for PIGEON (5-Partner Blackout Line).

Run:
    uvicorn hub.main:app --host 127.0.0.1 --port 8000 --workers 1
"""

from __future__ import annotations

import json
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from hub.codec import PacketDecodeError
from hub.db import PigeonDB
from hub.gemini_brief import GeminiBriefError, GeminiBriefService, GroundingViolationError
from hub.vonage_client import (
    VonageAuthError,
    VonageConfigError,
    VonageError,
    VonageForbiddenError,
    VonageService,
    extract_inbound_sms,
    verify_vonage_webhook,
)

load_dotenv()

logger = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).resolve().parent / "static"
LOCALHOST_CLIENTS = frozenset({"127.0.0.1", "::1", "localhost", "testclient"})


class IngestRequest(BaseModel):
    pgn1_text: str = Field(..., min_length=40, max_length=128)
    channel: Literal["qr", "audio", "mesh", "web", "demo"] = "demo"
    source_ref: str | None = Field(default=None, max_length=128)


class StatusUpdateRequest(BaseModel):
    status: Literal["open", "dispatched", "resolved"]
    ack_phone: str | None = Field(default=None, max_length=32)


class VerifyStartRequest(BaseModel):
    phone: str = Field(..., min_length=7, max_length=32)


class VerifyCheckRequest(BaseModel):
    request_id: str = Field(..., min_length=4, max_length=128)
    code: str = Field(..., min_length=4, max_length=12)


class BriefRequest(BaseModel):
    limit: int = Field(default=25, ge=1, le=50)


def _env_flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _is_localhost(request: Request) -> bool:
    host = request.client.host if request.client else ""
    return host in LOCALHOST_CLIENTS


def create_app(
    *,
    db_path: str | Path | None = None,
    vonage_service: VonageService | None = None,
    gemini_service: GeminiBriefService | None = None,
    allow_dev_ingest: bool | None = None,
    allow_dev_verify: bool | None = None,
    pin_gemini_on_startup: bool = True,
) -> FastAPI:
    resolved_db_path = db_path or os.environ.get("HUB_CHDB_PATH", "state/chdb")
    dev_ingest_enabled = _env_flag("HUB_ALLOW_DEV_INGEST", False) if allow_dev_ingest is None else allow_dev_ingest
    dev_verify_enabled = _env_flag("HUB_ALLOW_DEV_VERIFY", False) if allow_dev_verify is None else allow_dev_verify

    vonage = vonage_service or VonageService()
    gemini = gemini_service or GeminiBriefService()
    db_holder: dict[str, PigeonDB | None] = {"db": None}

    def get_db() -> PigeonDB:
        if db_holder["db"] is None:
            db_holder["db"] = PigeonDB(db_path=resolved_db_path)
            app.state.db = db_holder["db"]
        return db_holder["db"]

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        get_db()
        if pin_gemini_on_startup and gemini.is_configured:
            try:
                pinned = gemini.ensure_pinned_model()
                logger.info("PIGEON Hub startup pinned Gemini model: %s", pinned)
            except Exception as exc:  # pragma: no cover - startup resilience
                logger.warning("Gemini model startup pinning deferred: %s", exc)
        try:
            yield
        finally:
            if db_holder["db"] is not None:
                db_holder["db"].close()

    app = FastAPI(
        title="PIGEON Dispatch Hub",
        version="3.0.0",
        docs_url="/docs",
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.db = None
    app.state.vonage = vonage
    app.state.gemini = gemini

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        )
        return response

    @app.get("/", response_class=HTMLResponse)
    async def dashboard() -> HTMLResponse:
        index_path = STATIC_DIR / "index.html"
        if not index_path.exists():
            raise HTTPException(status_code=500, detail="Dashboard UI missing")
        return HTMLResponse(content=index_path.read_text(encoding="utf-8"))

    @app.get("/static/app.js")
    async def dashboard_js() -> Response:
        js_path = STATIC_DIR / "app.js"
        if not js_path.exists():
            raise HTTPException(status_code=404, detail="Dashboard script missing")
        return Response(
            content=js_path.read_text(encoding="utf-8"),
            media_type="application/javascript; charset=utf-8",
            headers={"Cache-Control": "no-cache"},
        )

    @app.get("/health")
    async def health() -> dict[str, Any]:
        db = get_db()
        stats = db.get_stats()
        return {
            "status": "ok",
            "chdb": {
                "connected": True,
                "path": str(db.db_path),
                "unique_packets": stats["unique_packets"],
                "total_arrivals": stats["total_arrivals"],
            },
            "gemini": {
                "configured": gemini.is_configured,
                "pinned_model": gemini.pinned_model,
            },
            "vonage": {
                "webhook_secret_configured": vonage.has_webhook_secret,
                "verify_api_configured": vonage.has_api_credentials,
                "allowlist_count": len(vonage.allowlist),
            },
            "dev_modes": {
                "allow_dev_ingest_localhost": dev_ingest_enabled,
                "allow_dev_verify_localhost": dev_verify_enabled,
            },
        }

    @app.post("/webhooks/vonage/inbound")
    async def vonage_inbound_webhook(request: Request) -> dict[str, Any]:
        """Strictly verified Vonage Messages API inbound SMS webhook (HS256 JWT + SHA-256 payload_hash)."""
        raw_body = await request.body()
        try:
            verify_vonage_webhook(
                request.headers.get("authorization"),
                raw_body,
                vonage.signature_secret,
            )
        except VonageConfigError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except VonageAuthError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc

        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise HTTPException(status_code=400, detail="Malformed JSON webhook body") from exc

        try:
            pgn1_text, sender_ref = extract_inbound_sms(payload)
            result = get_db().ingest_packet(pgn1_text, channel="vonage_sms", source_ref=sender_ref)
        except PacketDecodeError as exc:
            raise HTTPException(status_code=422, detail=f"Invalid PacketV1 payload: {exc}") from exc

        return {"ok": True, "ingested": result}

    @app.post("/api/ingest")
    async def ingest_local_or_responder(body: IngestRequest, request: Request) -> dict[str, Any]:
        """Ingest a PGN1 packet from QR/Audio/Mesh/Demo.

        Requires either a valid Verify v2 responder bearer token OR explicit
        `HUB_ALLOW_DEV_INGEST=true` on localhost ONLY.
        """
        auth_header = request.headers.get("authorization")
        authorized = False
        if auth_header:
            try:
                vonage.verify_responder_token(auth_header)
                authorized = True
            except VonageAuthError as exc:
                raise HTTPException(status_code=401, detail=str(exc)) from exc
        elif dev_ingest_enabled and _is_localhost(request):
            authorized = True

        if not authorized:
            raise HTTPException(
                status_code=401,
                detail="Responder authentication required (or enable HUB_ALLOW_DEV_INGEST=true on localhost)",
            )

        try:
            result = get_db().ingest_packet(body.pgn1_text, channel=body.channel, source_ref=body.source_ref)
        except PacketDecodeError as exc:
            raise HTTPException(status_code=422, detail=f"Invalid PacketV1 payload: {exc}") from exc

        return {"ok": True, "ingested": result}

    @app.get("/api/stats")
    async def stats() -> dict[str, Any]:
        return get_db().get_stats()

    @app.get("/api/queue")
    async def queue(request: Request, limit: int = 100) -> dict[str, Any]:
        """Return triage queue. Exact floor/GPS are REDACTED unless valid responder bearer token is provided."""
        auth_header = request.headers.get("authorization")
        unlocked = False
        responder_id: str | None = None
        if auth_header:
            try:
                claims = vonage.verify_responder_token(auth_header)
                unlocked = True
                responder_id = claims["responder_id"]
            except VonageAuthError as exc:
                raise HTTPException(status_code=401, detail=str(exc)) from exc

        db = get_db()
        items = db.list_queue(unlocked=unlocked, limit=limit)
        return {
            "unlocked": unlocked,
            "responder_id": responder_id,
            "count": len(items),
            "stats": db.get_stats(),
            "packets": items,
        }

    @app.post("/api/packets/{packet_hash}/status")
    async def update_packet_status(
        packet_hash: str,
        body: StatusUpdateRequest,
        request: Request,
    ) -> dict[str, Any]:
        """Responder-only status transition (`open | dispatched | resolved`)."""
        try:
            claims = vonage.verify_responder_token(request.headers.get("authorization"))
        except VonageAuthError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc

        db = get_db()
        try:
            updated = db.update_status(packet_hash, body.status, claims["responder_id"])
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        ack_result: dict[str, Any] | None = None
        if body.ack_phone:
            # Only send outbound ACK when packet explicitly requested callback == 1
            matching = [p for p in db.list_queue(unlocked=False, limit=500) if p["packet_hash"] == updated["packet_hash"]]
            if matching and matching[0]["callback"]:
                try:
                    ack_result = vonage.send_demo_ack_sms(
                        body.ack_phone,
                        updated["packet_hash"],
                        sender_lang=matching[0]["sender_lang"],
                    )
                except VonageError as exc:
                    ack_result = {"sent": False, "error": str(exc)}
            else:
                ack_result = {"sent": False, "reason": "callback_flag_not_set"}

        return {"ok": True, "status": updated, "ack": ack_result}

    @app.post("/api/verify/start")
    async def verify_start(body: VerifyStartRequest, request: Request) -> dict[str, Any]:
        try:
            return vonage.start_verification(
                body.phone,
                allow_dev_local=(dev_verify_enabled and _is_localhost(request)),
            )
        except VonageForbiddenError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except VonageAuthError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except VonageConfigError as exc:
            logger.warning("Vonage Verify config error: %s", exc)
            raise HTTPException(status_code=503, detail="Vonage Verify service not configured") from exc
        except VonageError as exc:
            logger.warning("Vonage Verify upstream error: %s", exc)
            raise HTTPException(status_code=502, detail="Upstream verification service error") from exc

    @app.post("/api/verify/check")
    async def verify_check(body: VerifyCheckRequest) -> dict[str, Any]:
        try:
            return vonage.check_verification(body.request_id, body.code)
        except VonageAuthError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc
        except VonageError as exc:
            logger.warning("Vonage Verify check upstream error: %s", exc)
            raise HTTPException(status_code=502, detail="Upstream verification check error") from exc

    @app.post("/api/brief")
    async def coordinator_brief(body: BriefRequest | None = None) -> dict[str, Any]:
        """Generate a grounded Gemini CoordinatorBrief strictly from redacted ClickHouse rows."""
        limit = body.limit if body else 25
        redacted_rows = get_db().get_redacted_rows_for_brief(limit=limit)
        try:
            return gemini.generate_brief(redacted_rows)
        except GroundingViolationError as exc:
            logger.warning("Gemini grounding gate rejected output: %s", exc)
            raise HTTPException(status_code=502, detail="Grounding gate rejected unverified brief citations") from exc
        except GeminiBriefError as exc:
            logger.warning("Gemini brief service unavailable: %s", exc)
            raise HTTPException(status_code=503, detail="Coordinator brief service unavailable") from exc

    return app


app = create_app()
