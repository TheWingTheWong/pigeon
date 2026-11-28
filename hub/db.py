"""Embedded ClickHouse (chDB) 3-table dedup-safe store (+ eval_predictions).

Tables (in database `pigeon`):
1. `packets` (`ReplacingMergeTree(created_at)`): immutable insert-if-absent keyed by `packet_hash`.
2. `packet_status` (`ReplacingMergeTree(updated_at)`): monotonic status log so late duplicate
   arrivals across channels NEVER reset `dispatched`/`resolved` back to `open`.
3. `arrivals` (`MergeTree`): append-only log of every channel arrival, proving multi-channel
   dedup via `uniqExact(packet_hash)` vs `count()`.
4. `eval_predictions` (`MergeTree`): offline/eval benchmark telemetry table.

All writes and queries are serialized with a reentrant lock for safe single-worker FastAPI usage.
All inputs are strictly validated and inserted via `FORMAT JSONEachRow` (zero SQL injection).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from chdb import session as chdb_session

from hub.codec import DecodedPacket, unpack_pgn1

VALID_STATUSES = frozenset({"open", "dispatched", "resolved"})
VALID_CHANNELS = frozenset({"vonage_sms", "qr", "audio", "mesh", "web", "demo"})
_HASH64_RE = re.compile(r"^[0-9a-f]{64}$")
_RESPONDER_RE = re.compile(r"^[A-Za-z0-9_.:@+-]{1,64}$")
_DB_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")

# chDB 4.x EmbeddedServer is process-wide singleton per OS process.
# Reuse one Session safely and isolate distinct paths via per-path ClickHouse databases.
_SINGLETON_LOCK = threading.RLock()
_SINGLETON_PATH: Path | None = None
_SINGLETON_SESSION: chdb_session.Session | None = None


def _validate_db_name(name: str) -> str:
    cleaned = name.strip().lower()
    if not _DB_NAME_RE.fullmatch(cleaned):
        raise ValueError(f"Invalid ClickHouse database name: {name!r}")
    return cleaned


def _validate_hash64(value: str, name: str = "packet_hash") -> str:
    lowered = value.strip().lower()
    if not _HASH64_RE.fullmatch(lowered):
        raise ValueError(f"Invalid {name}: expected 64 lowercase hex characters")
    return lowered


def _validate_status(status: str) -> str:
    cleaned = status.strip().lower()
    if cleaned not in VALID_STATUSES:
        raise ValueError(f"Invalid status {status!r}; must be one of {sorted(VALID_STATUSES)}")
    return cleaned


def _validate_channel(channel: str) -> str:
    cleaned = channel.strip().lower()
    if cleaned not in VALID_CHANNELS:
        raise ValueError(f"Invalid channel {channel!r}; must be one of {sorted(VALID_CHANNELS)}")
    return cleaned


def _validate_responder_id(responder_id: str) -> str:
    cleaned = responder_id.strip()
    if not _RESPONDER_RE.fullmatch(cleaned):
        raise ValueError("Invalid responder_id format")
    return cleaned


def hash_source_ref(source_ref: str | None, salt: str = "") -> str:
    """Hash a sender identifier (e.g., phone number) before persistence so no raw PII hits ClickHouse."""
    if not source_ref:
        return "0" * 64
    return hashlib.sha256(f"{salt}:{source_ref.strip()}".encode("utf-8")).hexdigest()


def _utc_now_ms_str(min_after_ms: int | None = None) -> tuple[str, int]:
    now_ms = int(datetime.now(tz=timezone.utc).timestamp() * 1000)
    if min_after_ms is not None and now_ms <= min_after_ms:
        now_ms = min_after_ms + 1
    dt = datetime.fromtimestamp(now_ms / 1000.0, tz=timezone.utc)
    return dt.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3], now_ms


class PigeonDB:
    """Thread-safe embedded ClickHouse (chDB) storage engine for PIGEON Hub."""

    def __init__(
        self,
        db_path: str | Path = "state/chdb",
        *,
        database: str = "pigeon",
        source_hash_salt: str = "",
    ) -> None:
        global _SINGLETON_PATH, _SINGLETON_SESSION
        self.db_path = Path(db_path).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._source_hash_salt = source_hash_salt or os.environ.get("HUB_SOURCE_HASH_SALT", "")
        self._lock = _SINGLETON_LOCK
        self._last_status_ms: dict[str, int] = {}

        requested_db = _validate_db_name(database)
        with self._lock:
            if _SINGLETON_SESSION is None:
                _SINGLETON_PATH = self.db_path
                _SINGLETON_SESSION = chdb_session.Session(str(self.db_path))
                self.database = requested_db
            elif _SINGLETON_PATH == self.db_path:
                self.database = requested_db
            else:
                # EmbeddedServer already bound to _SINGLETON_PATH in this process;
                # isolate this distinct db_path in its own ClickHouse database.
                if requested_db == "pigeon":
                    suffix = hashlib.sha256(str(self.db_path).encode("utf-8")).hexdigest()[:12]
                    self.database = _validate_db_name(f"pigeon_{suffix}")
                else:
                    self.database = requested_db
            self._session = _SINGLETON_SESSION
            self._allowed_tables = {
                f"{self.database}.packets",
                f"{self.database}.packet_status",
                f"{self.database}.arrivals",
                f"{self.database}.eval_predictions",
            }
            self._init_schema()

    def close(self, *, shutdown_server: bool = False) -> None:
        global _SINGLETON_PATH, _SINGLETON_SESSION
        if shutdown_server:
            with self._lock:
                if _SINGLETON_SESSION is not None:
                    _SINGLETON_SESSION.close()
                    _SINGLETON_SESSION = None
                    _SINGLETON_PATH = None

    def _query_raw(self, sql: str, fmt: str = "JSON", params: dict[str, Any] | None = None) -> str:
        res = self._session.query(sql, fmt, params=params) if params else self._session.query(sql, fmt)
        return res.bytes().decode("utf-8") if res is not None else ""

    def _query_rows(self, sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        raw = self._query_raw(sql, "JSON", params=params)
        if not raw.strip():
            return []
        parsed = json.loads(raw)
        return parsed.get("data", [])

    def _insert_json_row(self, table: str, row: dict[str, Any]) -> None:
        """Insert a single row using ClickHouse JSONEachRow format (parameterized/injection-proof)."""
        full_table = f"{self.database}.{table}"
        if full_table not in self._allowed_tables:
            raise ValueError(f"Unsupported table: {full_table}")
        payload = json.dumps(row, separators=(",", ":"), ensure_ascii=False)
        self._session.query(f"INSERT INTO {full_table} FORMAT JSONEachRow\n{payload}")

    def _init_schema(self) -> None:
        db = self.database
        with self._lock:
            self._session.query(f"CREATE DATABASE IF NOT EXISTS {db}")

            self._session.query(
                f"""
                CREATE TABLE IF NOT EXISTS {db}.packets (
                    packet_hash String,
                    pgn1_text String,
                    raw_hex String,
                    version UInt8,
                    flags UInt8,
                    didnt_fit UInt8,
                    sender_confirmed UInt8,
                    ack_requested UInt8,
                    low_confidence UInt8,
                    time_code UInt32,
                    reported_at_unix Nullable(Int64),
                    has_gps UInt8,
                    lat Nullable(Float64),
                    lon Nullable(Float64),
                    lat_rounded Nullable(Float64),
                    lon_rounded Nullable(Float64),
                    grid_cell String,
                    urgency UInt8,
                    people Nullable(UInt8),
                    people_plus UInt8,
                    medical_json String,
                    hazards_json String,
                    needs_json String,
                    mobility String,
                    floor Nullable(Int16),
                    building_part String,
                    lift String,
                    callback UInt8,
                    sender_lang String,
                    triage_score UInt32,
                    created_at DateTime64(3, 'UTC')
                )
                ENGINE = ReplacingMergeTree(created_at)
                ORDER BY packet_hash
                """
            )

            self._session.query(
                f"""
                CREATE TABLE IF NOT EXISTS {db}.packet_status (
                    packet_hash String,
                    status String,
                    updated_at DateTime64(3, 'UTC'),
                    responder_id String
                )
                ENGINE = ReplacingMergeTree(updated_at)
                ORDER BY packet_hash
                """
            )

            self._session.query(
                f"""
                CREATE TABLE IF NOT EXISTS {db}.arrivals (
                    arrival_id String,
                    packet_hash String,
                    channel String,
                    received_at DateTime64(3, 'UTC'),
                    source_hash String
                )
                ENGINE = MergeTree
                ORDER BY (received_at, packet_hash)
                """
            )

            self._session.query(
                f"""
                CREATE TABLE IF NOT EXISTS {db}.eval_predictions (
                    run_id String,
                    sample_id String,
                    model_name String,
                    fixes_needed UInt16,
                    invented_facts UInt16,
                    downgraded_criticals UInt16,
                    exact_match UInt8,
                    latency_ms Float32,
                    created_at DateTime64(3, 'UTC')
                )
                ENGINE = MergeTree
                ORDER BY (run_id, sample_id)
                """
            )

    def _packet_exists_locked(self, packet_hash: str) -> bool:
        safe_hash = _validate_hash64(packet_hash)
        rows = self._query_rows(
            f"SELECT count() AS cnt FROM {self.database}.packets WHERE packet_hash = {{packet_hash:String}}",
            params={"packet_hash": safe_hash},
        )
        return bool(rows and int(rows[0]["cnt"]) > 0)

    def ingest_packet(
        self,
        raw_pgn1: str,
        channel: str = "demo",
        source_ref: str | None = None,
    ) -> dict[str, Any]:
        """Decode PGN1 packet, store once in `packets`, record arrival, preserve existing status."""
        safe_channel = _validate_channel(channel)
        decoded: DecodedPacket = unpack_pgn1(raw_pgn1)
        source_hash = hash_source_ref(source_ref, salt=self._source_hash_salt)
        arrival_id = uuid.uuid4().hex

        with self._lock:
            now_str, now_ms = _utc_now_ms_str()
            already_exists = self._packet_exists_locked(decoded.packet_hash)

            if not already_exists:
                self._insert_json_row(
                    "packets",
                    {
                        "packet_hash": decoded.packet_hash,
                        "pgn1_text": decoded.pgn1_text,
                        "raw_hex": decoded.raw_hex,
                        "version": decoded.version,
                        "flags": decoded.flags,
                        "didnt_fit": int(decoded.didnt_fit),
                        "sender_confirmed": int(decoded.sender_confirmed),
                        "ack_requested": int(decoded.ack_requested),
                        "low_confidence": int(decoded.low_confidence),
                        "time_code": decoded.time_code,
                        "reported_at_unix": decoded.reported_at_unix,
                        "has_gps": int(decoded.has_gps),
                        "lat": decoded.lat,
                        "lon": decoded.lon,
                        "lat_rounded": decoded.lat_rounded,
                        "lon_rounded": decoded.lon_rounded,
                        "grid_cell": decoded.grid_cell,
                        "urgency": decoded.urgency,
                        "people": decoded.people,
                        "people_plus": int(decoded.people_plus),
                        "medical_json": json.dumps(decoded.medical, separators=(",", ":")),
                        "hazards_json": json.dumps(decoded.hazards, separators=(",", ":")),
                        "needs_json": json.dumps(decoded.needs, separators=(",", ":")),
                        "mobility": decoded.mobility,
                        "floor": decoded.floor,
                        "building_part": decoded.building_part,
                        "lift": decoded.lift,
                        "callback": int(decoded.callback),
                        "sender_lang": decoded.sender_lang,
                        "triage_score": decoded.triage_score,
                        "created_at": now_str,
                    },
                )
                self._insert_json_row(
                    "packet_status",
                    {
                        "packet_hash": decoded.packet_hash,
                        "status": "open",
                        "updated_at": now_str,
                        "responder_id": "system",
                    },
                )
                self._last_status_ms[decoded.packet_hash] = now_ms

            # Always record channel arrival (proves multi-channel dedup without resetting status)
            self._insert_json_row(
                "arrivals",
                {
                    "arrival_id": arrival_id,
                    "packet_hash": decoded.packet_hash,
                    "channel": safe_channel,
                    "received_at": now_str,
                    "source_hash": source_hash,
                },
            )

            current_status = self.get_packet_status(decoded.packet_hash)

        return {
            "packet_hash": decoded.packet_hash,
            "pgn1_text": decoded.pgn1_text,
            "arrival_id": arrival_id,
            "channel": safe_channel,
            "deduplicated": already_exists,
            "status": current_status["status"],
            "triage_score": decoded.triage_score,
            "urgency": decoded.urgency,
            "callback": decoded.callback,
            "sender_lang": decoded.sender_lang,
        }

    def get_packet_status(self, packet_hash: str) -> dict[str, Any]:
        safe_hash = _validate_hash64(packet_hash)
        with self._lock:
            rows = self._query_rows(
                f"""
                SELECT
                    argMax(status, updated_at) AS latest_status,
                    argMax(responder_id, updated_at) AS latest_responder_id,
                    max(updated_at) AS latest_updated_at
                FROM {self.database}.packet_status
                WHERE packet_hash = {{packet_hash:String}}
                """,
                params={"packet_hash": safe_hash},
            )
            if not rows or not rows[0].get("latest_status"):
                raise KeyError(f"Packet not found: {safe_hash}")
            return {
                "packet_hash": safe_hash,
                "status": rows[0]["latest_status"],
                "responder_id": rows[0]["latest_responder_id"],
                "updated_at": rows[0]["latest_updated_at"],
            }

    def update_status(self, packet_hash: str, status: str, responder_id: str) -> dict[str, Any]:
        """Update responder dispatch status without touching immutable packet data."""
        safe_hash = _validate_hash64(packet_hash)
        safe_status = _validate_status(status)
        safe_responder = _validate_responder_id(responder_id)

        with self._lock:
            if not self._packet_exists_locked(safe_hash):
                raise KeyError(f"Packet not found: {safe_hash}")

            prev_ms = self._last_status_ms.get(safe_hash)
            now_str, now_ms = _utc_now_ms_str(min_after_ms=prev_ms)
            self._insert_json_row(
                "packet_status",
                {
                    "packet_hash": safe_hash,
                    "status": safe_status,
                    "updated_at": now_str,
                    "responder_id": safe_responder,
                },
            )
            self._last_status_ms[safe_hash] = now_ms

        return {
            "packet_hash": safe_hash,
            "status": safe_status,
            "responder_id": safe_responder,
            "updated_at": now_str,
        }

    def list_queue(self, *, unlocked: bool = False, limit: int = 100) -> list[dict[str, Any]]:
        """List deduplicated triage queue ordered by triage_score DESC, created_at ASC."""
        safe_limit = max(1, min(int(limit), 500))
        db = self.database
        with self._lock:
            rows = self._query_rows(
                f"""
                SELECT
                    p.packet_hash AS packet_hash,
                    any(p.pgn1_text) AS pgn1_text,
                    any(p.raw_hex) AS raw_hex,
                    any(p.didnt_fit) AS didnt_fit,
                    any(p.sender_confirmed) AS sender_confirmed,
                    any(p.ack_requested) AS ack_requested,
                    any(p.low_confidence) AS low_confidence,
                    any(p.reported_at_unix) AS reported_at_unix,
                    any(p.has_gps) AS has_gps,
                    any(p.lat) AS lat,
                    any(p.lon) AS lon,
                    any(p.lat_rounded) AS lat_rounded,
                    any(p.lon_rounded) AS lon_rounded,
                    any(p.grid_cell) AS grid_cell,
                    any(p.urgency) AS urgency,
                    any(p.people) AS people,
                    any(p.people_plus) AS people_plus,
                    any(p.medical_json) AS medical_json,
                    any(p.hazards_json) AS hazards_json,
                    any(p.needs_json) AS needs_json,
                    any(p.mobility) AS mobility,
                    any(p.floor) AS floor,
                    any(p.building_part) AS building_part,
                    any(p.lift) AS lift,
                    any(p.callback) AS callback,
                    any(p.sender_lang) AS sender_lang,
                    any(p.triage_score) AS triage_score,
                    min(p.created_at) AS created_at,
                    s.latest_status AS status,
                    s.latest_responder_id AS responder_id,
                    s.latest_updated_at AS status_updated_at,
                    a.arrival_count AS arrival_count,
                    a.channels AS channels
                FROM {db}.packets AS p
                LEFT JOIN (
                    SELECT
                        packet_hash,
                        argMax(status, updated_at) AS latest_status,
                        argMax(responder_id, updated_at) AS latest_responder_id,
                        max(updated_at) AS latest_updated_at
                    FROM {db}.packet_status
                    GROUP BY packet_hash
                ) AS s ON p.packet_hash = s.packet_hash
                LEFT JOIN (
                    SELECT
                        packet_hash,
                        count() AS arrival_count,
                        groupUniqArray(channel) AS channels
                    FROM {db}.arrivals
                    GROUP BY packet_hash
                ) AS a ON p.packet_hash = a.packet_hash
                GROUP BY
                    p.packet_hash,
                    s.latest_status,
                    s.latest_responder_id,
                    s.latest_updated_at,
                    a.arrival_count,
                    a.channels
                ORDER BY triage_score DESC, created_at ASC
                LIMIT {safe_limit}
                """
            )

        items: list[dict[str, Any]] = []
        for row in rows:
            medical = json.loads(row["medical_json"])
            hazards = json.loads(row["hazards_json"])
            needs = json.loads(row["needs_json"])
            exact_floor = row["floor"]
            exact_lat = row["lat"]
            exact_lon = row["lon"]
            exact_building_part = row["building_part"]

            item: dict[str, Any] = {
                "packet_hash": row["packet_hash"],
                "pgn1_text": row["pgn1_text"],
                "raw_hex": row["raw_hex"],
                "triage_score": int(row["triage_score"]),
                "urgency": int(row["urgency"]),
                "status": row["status"] or "open",
                "responder_id": row["responder_id"] or "system",
                "status_updated_at": row["status_updated_at"],
                "created_at": row["created_at"],
                "arrival_count": int(row["arrival_count"] or 0),
                "channels": sorted(row["channels"] or []),
                "people": row["people"],
                "people_plus": bool(row["people_plus"]),
                "medical": medical,
                "hazards": hazards,
                "needs": needs,
                "mobility": row["mobility"],
                "lift": row["lift"],
                "didnt_fit": bool(row["didnt_fit"]),
                "sender_confirmed": bool(row["sender_confirmed"]),
                "ack_requested": bool(row["ack_requested"]),
                "low_confidence": bool(row["low_confidence"]),
                "callback": bool(row["callback"]),
                "sender_lang": row["sender_lang"],
                "reported_at_unix": row["reported_at_unix"],
                "has_gps": bool(row["has_gps"]),
                "lat_rounded": row["lat_rounded"],
                "lon_rounded": row["lon_rounded"],
                "grid_cell": row["grid_cell"],
                "floor_high_risk": bool(exact_floor is not None and int(exact_floor) >= 3),
                "redacted": not unlocked,
            }
            if unlocked:
                item["lat"] = exact_lat
                item["lon"] = exact_lon
                item["floor"] = exact_floor
                item["building_part"] = exact_building_part
            else:
                item["lat"] = None
                item["lon"] = None
                item["floor"] = None
                item["building_part"] = "redacted"
            items.append(item)

        return items

    def get_stats(self) -> dict[str, Any]:
        """Return multi-channel deduplication statistics using uniqExact(packet_hash)."""
        db = self.database
        with self._lock:
            arrival_rows = self._query_rows(
                f"""
                SELECT
                    uniqExact(packet_hash) AS unique_packets,
                    count() AS total_arrivals
                FROM {db}.arrivals
                """
            )
            channel_rows = self._query_rows(
                f"""
                SELECT
                    channel,
                    count() AS arrivals,
                    uniqExact(packet_hash) AS unique_packets
                FROM {db}.arrivals
                GROUP BY channel
                ORDER BY arrivals DESC
                """
            )
            status_rows = self._query_rows(
                f"""
                SELECT latest_status AS status, count() AS cnt
                FROM (
                    SELECT packet_hash, argMax(status, updated_at) AS latest_status
                    FROM {db}.packet_status
                    GROUP BY packet_hash
                )
                GROUP BY latest_status
                """
            )

        unique_packets = int(arrival_rows[0]["unique_packets"]) if arrival_rows else 0
        total_arrivals = int(arrival_rows[0]["total_arrivals"]) if arrival_rows else 0
        by_channel = {
            r["channel"]: {
                "arrivals": int(r["arrivals"]),
                "unique_packets": int(r["unique_packets"]),
            }
            for r in channel_rows
        }
        by_status = {"open": 0, "dispatched": 0, "resolved": 0}
        for r in status_rows:
            if r["status"] in by_status:
                by_status[r["status"]] = int(r["cnt"])

        return {
            "unique_packets": unique_packets,
            "total_arrivals": total_arrivals,
            "duplicates_collapsed": max(0, total_arrivals - unique_packets),
            "by_channel": by_channel,
            "by_status": by_status,
        }

    def get_redacted_rows_for_brief(self, limit: int = 25) -> list[dict[str, Any]]:
        """Return strictly redacted, bounded rows for Gemini CoordinatorBrief.

        ZERO raw text, ZERO phone numbers, ZERO exact GPS coordinates, ZERO exact floor.
        Only coarse ~500m grid_cell and structured rescue state flags.
        """
        queue = self.list_queue(unlocked=False, limit=max(1, min(int(limit), 50)))
        redacted_rows: list[dict[str, Any]] = []
        for item in queue:
            med_active = {k: v for k, v in item["medical"].items() if v in ("yes", "critical")}
            haz_active = {k: v for k, v in item["hazards"].items() if v in ("yes", "critical")}
            need_active = {k: v for k, v in item["needs"].items() if v in ("yes", "critical")}
            redacted_rows.append(
                {
                    "packet_hash": item["packet_hash"],
                    "urgency": item["urgency"],
                    "triage_score": item["triage_score"],
                    "status": item["status"],
                    "grid_cell": item["grid_cell"],
                    "people": item["people"],
                    "people_plus": item["people_plus"],
                    "medical_flagged": med_active,
                    "hazards_flagged": haz_active,
                    "needs_flagged": need_active,
                    "mobility": item["mobility"],
                    "lift": item["lift"],
                    "floor_high_risk": item["floor_high_risk"],
                    "didnt_fit": item["didnt_fit"],
                    "sender_lang": item["sender_lang"],
                    "callback": item["callback"],
                    "channels": item["channels"],
                    "arrival_count": item["arrival_count"],
                }
            )
        return redacted_rows

    def record_eval_prediction(
        self,
        *,
        run_id: str,
        sample_id: str,
        model_name: str,
        fixes_needed: int,
        invented_facts: int,
        downgraded_criticals: int,
        exact_match: bool,
        latency_ms: float,
    ) -> None:
        now_str, _ = _utc_now_ms_str()
        with self._lock:
            self._insert_json_row(
                "eval_predictions",
                {
                    "run_id": run_id[:64],
                    "sample_id": sample_id[:64],
                    "model_name": model_name[:128],
                    "fixes_needed": max(0, int(fixes_needed)),
                    "invented_facts": max(0, int(invented_facts)),
                    "downgraded_criticals": max(0, int(downgraded_criticals)),
                    "exact_match": int(bool(exact_match)),
                    "latency_ms": float(latency_ms),
                    "created_at": now_str,
                },
            )
