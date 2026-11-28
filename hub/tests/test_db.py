"""Unit tests for hub.db (embedded ClickHouse chDB 3-table dedup-safe store)."""

from __future__ import annotations

from pathlib import Path

import pytest

from hub.codec import GOLDEN_OLENA_HEX, GOLDEN_OLENA_PGN1, crc16_ccitt_false, encode_pgn1_from_bytes
from hub.db import PigeonDB


def _make_second_packet(*, urgency: int = 2, didnt_fit: bool = True, sender_lang: int = 5) -> str:
    raw = bytearray.fromhex(GOLDEN_OLENA_HEX)[:21]
    # Set didnt_fit bit (b4)
    if didnt_fit:
        raw[0] |= 0x08
    else:
        raw[0] &= ~0x08
    # Set urgency (bits 80..81 = top 2 bits of byte 10)
    raw[10] = (raw[10] & 0x3F) | ((urgency & 0x03) << 6)
    # Set sender_lang (bits 165..167 = low 3 bits of byte 20)
    raw[20] = (raw[20] & 0xF8) | (sender_lang & 0x07)
    crc = crc16_ccitt_false(bytes(raw))
    full = bytes(raw) + crc.to_bytes(2, "big")
    return encode_pgn1_from_bytes(full)


def test_chdb_multichannel_dedup_and_status_preservation(tmp_path: Path) -> None:
    db = PigeonDB(db_path=tmp_path / "chdb")
    try:
        # 1. First arrival via audio
        r1 = db.ingest_packet(GOLDEN_OLENA_PGN1, channel="audio", source_ref="mic-1")
        assert r1["deduplicated"] is False
        assert r1["status"] == "open"
        pkt_hash = r1["packet_hash"]

        # 2. Responder dispatches packet
        upd = db.update_status(pkt_hash, "dispatched", "resp_alpha")
        assert upd["status"] == "dispatched"

        # 3. Late duplicate arrives via Vonage SMS AND QR -> MUST NOT reset dispatched -> open!
        r2 = db.ingest_packet(GOLDEN_OLENA_PGN1, channel="vonage_sms", source_ref="+491701112222")
        assert r2["deduplicated"] is True
        assert r2["status"] == "dispatched"

        r3 = db.ingest_packet(GOLDEN_OLENA_PGN1, channel="qr")
        assert r3["deduplicated"] is True
        assert r3["status"] == "dispatched"

        # 4. Stats prove uniqExact(packet_hash) == 1 across 3 arrivals
        stats = db.get_stats()
        assert stats["unique_packets"] == 1
        assert stats["total_arrivals"] == 3
        assert stats["duplicates_collapsed"] == 2
        assert stats["by_status"]["dispatched"] == 1
        assert stats["by_status"]["open"] == 0
        assert set(stats["by_channel"].keys()) == {"audio", "vonage_sms", "qr"}

        # 5. Queue redaction vs responder unlock
        redacted_q = db.list_queue(unlocked=False)
        assert len(redacted_q) == 1
        assert redacted_q[0]["redacted"] is True
        assert redacted_q[0]["floor"] is None
        assert redacted_q[0]["lat"] is None
        assert redacted_q[0]["lon"] is None
        assert redacted_q[0]["building_part"] == "redacted"
        assert redacted_q[0]["grid_cell"] != "unknown"
        assert redacted_q[0]["status"] == "dispatched"
        assert redacted_q[0]["arrival_count"] == 3
        assert sorted(redacted_q[0]["channels"]) == ["audio", "qr", "vonage_sms"]

        unlocked_q = db.list_queue(unlocked=True)
        assert unlocked_q[0]["redacted"] is False
        assert unlocked_q[0]["floor"] == 4
        assert unlocked_q[0]["lat"] is not None and abs(unlocked_q[0]["lat"] - 52.4569) < 0.001
    finally:
        db.close()


def test_redacted_rows_for_brief_and_triage_ordering(tmp_path: Path) -> None:
    db = PigeonDB(db_path=tmp_path / "chdb")
    try:
        second_pgn1 = _make_second_packet(urgency=2, didnt_fit=True, sender_lang=5)
        db.ingest_packet(second_pgn1, channel="mesh")
        db.ingest_packet(GOLDEN_OLENA_PGN1, channel="vonage_sms", source_ref="+491709998888")

        rows = db.get_redacted_rows_for_brief(limit=25)
        assert len(rows) == 2
        # Higher triage_score (urgency 3 Olena) must come first
        assert rows[0]["urgency"] == 3
        assert rows[1]["urgency"] == 2
        assert rows[1]["didnt_fit"] is True
        assert rows[1]["sender_lang"] == "ar"

        # Strictly zero PII / exact coordinates / exact floor in redacted brief rows
        for row in rows:
            for forbidden in ("lat", "lon", "floor", "phone", "raw_text", "source_ref", "building_part"):
                assert forbidden not in row
            assert "grid_cell" in row
            assert "floor_high_risk" in row
    finally:
        db.close()


def test_db_rejects_sql_injection_inputs(tmp_path: Path) -> None:
    db = PigeonDB(db_path=tmp_path / "chdb")
    try:
        with pytest.raises(ValueError):
            db.update_status("abc' OR '1'='1", "dispatched", "resp_1")
        with pytest.raises(ValueError):
            db.update_status("0" * 64, "invalid_status", "resp_1")
        with pytest.raises(ValueError):
            db.ingest_packet(GOLDEN_OLENA_PGN1, channel="evil'; DROP TABLE pigeon.packets; --")
    finally:
        db.close()
