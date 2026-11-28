"""Unit tests for hub.codec (PacketV1 unpack-only port)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from hub.codec import (
    CROCKFORD_ALPHABET,
    GOLDEN_OLENA_HEX,
    GOLDEN_OLENA_PGN1,
    PacketDecodeError,
    crc16_ccitt_false,
    decode_pgn1_to_bytes,
    encode_pgn1_from_bytes,
    extract_pgn1_from_text,
    unpack_bytes,
    unpack_hex,
    unpack_pgn1,
)


def _with_valid_crc(payload21: bytes) -> bytes:
    assert len(payload21) == 21
    crc = crc16_ccitt_false(payload21)
    return payload21 + crc.to_bytes(2, "big")


def test_crc16_ccitt_false_standard_check_value() -> None:
    assert crc16_ccitt_false(b"123456789") == 0x29B1


def test_olena_golden_vector_hex_and_pgn1_exact_match() -> None:
    pkt_hex = unpack_hex(GOLDEN_OLENA_HEX)
    pkt_txt = unpack_pgn1(GOLDEN_OLENA_PGN1)
    assert pkt_hex == pkt_txt

    assert pkt_txt.raw_hex == GOLDEN_OLENA_HEX
    assert pkt_txt.pgn1_text == GOLDEN_OLENA_PGN1
    assert pkt_txt.version == 1
    assert pkt_txt.didnt_fit is False
    assert pkt_txt.sender_confirmed is True
    assert pkt_txt.ack_requested is False
    assert pkt_txt.low_confidence is False
    assert pkt_txt.time_code == 0x001861
    assert pkt_txt.reported_at_iso == "2026-01-05T08:00:00+00:00"
    assert pkt_txt.has_gps is True
    assert pkt_txt.lat is not None and abs(pkt_txt.lat - 52.4569) < 0.001
    assert pkt_txt.lon is not None and abs(pkt_txt.lon - 13.3218) < 0.001
    assert pkt_txt.urgency == 3
    assert pkt_txt.people == 4
    assert pkt_txt.people_plus is False
    assert pkt_txt.medical["insulin"] == "critical"
    assert pkt_txt.medical["infant"] == "yes"
    assert pkt_txt.hazards["cold"] == "yes"
    assert pkt_txt.needs["heat"] == "yes"
    assert pkt_txt.needs["medication"] == "critical"
    assert pkt_txt.mobility == "needs_help"
    assert pkt_txt.floor == 4
    assert pkt_txt.building_part == "unknown"
    assert pkt_txt.lift == "broken"
    assert pkt_txt.callback is False
    assert pkt_txt.sender_lang == "uk"
    assert pkt_txt.crc16 == 0x7585
    # 16384*3 + 500*1(insulin) + 300*1(medication) + 150*1(lift broken & floor>=3) + 100*1(infant)
    assert pkt_txt.triage_score == 50202


def test_crockford_normalization_and_sms_extraction() -> None:
    # Replace 0->O, 1->I/L, insert hyphens and lowercase
    noisy = GOLDEN_OLENA_PGN1.replace("0", "o").replace("1", "l", 1).replace("1", "i", 1)
    hyphenated = f"  pgn1:{noisy[5:13]}-{noisy[13:25]} {noisy[25:]}  "
    pkt = unpack_pgn1(hyphenated)
    assert pkt.raw_hex == GOLDEN_OLENA_HEX
    assert pkt.pgn1_text == GOLDEN_OLENA_PGN1

    sms = f"HELP {GOLDEN_OLENA_PGN1} please"
    assert extract_pgn1_from_text(sms) == GOLDEN_OLENA_PGN1


def test_every_single_character_crockford_tamper_rejected() -> None:
    body = GOLDEN_OLENA_PGN1[5:]
    assert len(body) == 37
    for idx, ch in enumerate(body):
        pos = CROCKFORD_ALPHABET.index(ch)
        tampered_ch = CROCKFORD_ALPHABET[(pos + 1) % 32]
        tampered = "PGN1:" + body[:idx] + tampered_ch + body[idx + 1 :]
        with pytest.raises(PacketDecodeError):
            unpack_pgn1(tampered)


def test_rejects_invalid_version_half_sentinel_and_reserved_enums() -> None:
    base21 = bytearray.fromhex(GOLDEN_OLENA_HEX)[:21]

    # 1. Wrong version (version = 2 instead of 1)
    bad_ver = bytearray(base21)
    bad_ver[0] = (2 << 4) | (bad_ver[0] & 0x0F)
    with pytest.raises(PacketDecodeError, match="version"):
        unpack_bytes(_with_valid_crc(bytes(bad_ver)))

    # 2. Half-sentinel GPS (lat_q == 0xFFFFFF, lon_q valid)
    bad_gps_lat = bytearray(base21)
    bad_gps_lat[4:7] = b"\xff\xff\xff"
    with pytest.raises(PacketDecodeError, match="half-sentinel"):
        unpack_bytes(_with_valid_crc(bytes(bad_gps_lat)))

    # 3. Half-sentinel GPS (lon_q == 0xFFFFFF, lat_q valid)
    bad_gps_lon = bytearray(base21)
    bad_gps_lon[7:10] = b"\xff\xff\xff"
    with pytest.raises(PacketDecodeError, match="half-sentinel"):
        unpack_bytes(_with_valid_crc(bytes(bad_gps_lon)))

    # 4. Both GPS unknown (0xFFFFFF, 0xFFFFFF) IS valid
    both_unknown = bytearray(base21)
    both_unknown[4:10] = b"\xff\xff\xff\xff\xff\xff"
    decoded_no_gps = unpack_bytes(_with_valid_crc(bytes(both_unknown)))
    assert decoded_no_gps.has_gps is False
    assert decoded_no_gps.lat is None and decoded_no_gps.lon is None
    assert decoded_no_gps.grid_cell == "unknown"

    # 5. Reserved mobility = 6 (bits 150..152: b18 low 2 bits = 11, b19 top bit = 0)
    bad_mob = bytearray(base21)
    bad_mob[18] = (bad_mob[18] & 0xFC) | 0x03
    bad_mob[19] = bad_mob[19] & 0x7F
    with pytest.raises(PacketDecodeError, match="mobility"):
        unpack_bytes(_with_valid_crc(bytes(bad_mob)))

    # 6. Reserved building_part = 7 (bits 159..161: b19 bit 0 = 1, b20 top 2 bits = 11)
    bad_bldg = bytearray(base21)
    bad_bldg[19] = bad_bldg[19] | 0x01
    bad_bldg[20] = bad_bldg[20] | 0xC0
    with pytest.raises(PacketDecodeError, match="building_part"):
        unpack_bytes(_with_valid_crc(bytes(bad_bldg)))

    # 7. Reserved sender_lang = 7 (bits 165..167: b20 low 3 bits = 111)
    bad_lang = bytearray(base21)
    bad_lang[20] = (bad_lang[20] & 0xF8) | 0x07
    with pytest.raises(PacketDecodeError, match="sender_lang"):
        unpack_bytes(_with_valid_crc(bytes(bad_lang)))


def test_rejects_malformed_pgn1_strings() -> None:
    for bad in ("", "PGN2:" + GOLDEN_OLENA_PGN1[5:], "PGN1:SHORT", "PGN1:" + "U" * 37):
        with pytest.raises(PacketDecodeError):
            decode_pgn1_to_bytes(bad)

    # Non-zero trailing pad bit (LSB of 185-bit integer == 1)
    raw = bytes.fromhex(GOLDEN_OLENA_HEX)
    val_bad = (int.from_bytes(raw, "big") << 1) | 1
    chars = "".join(CROCKFORD_ALPHABET[(val_bad >> (i * 5)) & 0x1F] for i in range(36, -1, -1))
    with pytest.raises(PacketDecodeError, match="padding bit"):
        decode_pgn1_to_bytes("PGN1:" + chars)


def test_ts_golden_vectors_when_present() -> None:
    """Automatically validates against all 200 TS-generated vectors in codec/golden_vectors.json when present."""
    vectors_path = Path(__file__).resolve().parents[2] / "codec" / "golden_vectors.json"
    if not vectors_path.exists():
        pytest.skip("codec/golden_vectors.json not yet generated by Agent B")

    payload = json.loads(vectors_path.read_text(encoding="utf-8"))
    vectors = payload["vectors"] if isinstance(payload, dict) and "vectors" in payload else payload
    assert isinstance(vectors, list) and len(vectors) >= 1

    for idx, vec in enumerate(vectors):
        hex_str = vec.get("hex") or vec.get("raw_hex") or vec.get("bytes_hex")
        pgn1_str = vec.get("pgn1") or vec.get("text") or vec.get("pgn1_text")
        assert hex_str or pgn1_str, f"Vector {idx} missing hex/pgn1"

        decoded_from_hex = unpack_hex(hex_str) if hex_str else None
        decoded_from_pgn1 = unpack_pgn1(pgn1_str) if pgn1_str else None

        if decoded_from_hex and decoded_from_pgn1:
            assert decoded_from_hex == decoded_from_pgn1, f"Vector {idx} hex vs pgn1 mismatch"
        decoded = decoded_from_pgn1 or decoded_from_hex
        assert decoded is not None

        if hex_str:
            assert decoded.raw_hex == hex_str.strip().upper()
            assert encode_pgn1_from_bytes(bytes.fromhex(hex_str)) == decoded.pgn1_text
        if pgn1_str:
            assert decoded.pgn1_text == pgn1_str.strip().upper()
        if "triage_score" in vec:
            assert decoded.triage_score == vec["triage_score"]
        if "packet_hash" in vec:
            assert decoded.packet_hash == vec["packet_hash"].lower()
