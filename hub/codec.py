"""Unpack-only Python port of PIGEON PacketV1 (184-bit / 23-byte wire format).

Strictly matches SPEC.md §1.1–1.3 bit-for-bit:
- Big-endian (MSB-first) bit offsets 0..183 over 23 bytes.
- CRC-16/CCITT-FALSE (poly=0x1021, init=0xFFFF, xorout=0x0000) over bytes[0..20].
- Crockford Base32 framing: PGN1:<37 chars> encoding (int(bytes) << 1).
- Overflow-proof triage_score computation.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

PACKET_BYTES = 23
PACKET_BITS = 184
EPOCH_2026_UNIX = 1767225600  # 2026-01-01T00:00:00Z
GPS_MAX_Q = 16777214  # 0xFFFFFE
GPS_UNKNOWN = 0xFFFFFF

CROCKFORD_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
CROCKFORD_DECODE: dict[str, int] = {ch: idx for idx, ch in enumerate(CROCKFORD_ALPHABET)}
# Standard Crockford normalization aliases
CROCKFORD_DECODE["I"] = 1
CROCKFORD_DECODE["L"] = 1
CROCKFORD_DECODE["O"] = 0

TRI_STATE = ("unknown", "no", "yes", "critical")

MEDICAL_KEYS = (
    "insulin",
    "dialysis",
    "oxygen",
    "powered_device",
    "cardiac",
    "breathing",
    "unconscious",
    "bleeding",
    "fracture",
    "burns",
    "hypothermia",
    "pregnancy",
    "infant",
    "elderly_frail",
    "medication_other",
    "mental_crisis",
)

HAZARD_KEYS = (
    "cold",
    "fire",
    "smoke_co",
    "gas",
    "water",
    "structural",
    "electrical",
    "violence",
)

NEED_KEYS = (
    "heat",
    "water",
    "food",
    "power",
    "medication",
    "evacuation",
    "transport",
    "information",
)

MOBILITY_MAP: dict[int, str] = {
    0: "unknown",
    1: "ok",
    2: "needs_help",
    3: "wheelchair",
    4: "bedbound",
    5: "trapped",
}

BUILDING_PART_MAP: dict[int, str] = {
    0: "unknown",
    1: "front",
    2: "rear",
    3: "side_wing",
    4: "courtyard",
    5: "other",
}

LIFT_MAP: dict[int, str] = {
    0: "unknown",
    1: "working",
    2: "broken",
    3: "none",
}

SENDER_LANG_MAP: dict[int, str] = {
    0: "unknown",
    1: "de",
    2: "en",
    3: "uk",
    4: "tr",
    5: "ar",
    6: "other",
}

# Frozen golden vector (Olena, Floor 4, Card A: Pen empty)
GOLDEN_OLENA_HEX = "14001861CA9AF8897928D300000202000203010C237585"
GOLDEN_OLENA_PGN1 = "PGN1:2G01GREAKBW8JY98TC0000G20010608C4DTRA"

_PGN1_EXTRACT_RE = re.compile(r"(PGN1:[0-9A-Za-z-]{37,64})", re.IGNORECASE)


class PacketDecodeError(ValueError):
    """Raised when a PacketV1 binary payload or PGN1 text fails validation."""


def crc16_ccitt_false(data: bytes) -> int:
    """Compute CRC-16/CCITT-FALSE (poly=0x1021, init=0xFFFF, xorout=0x0000).

    Check value: crc16_ccitt_false(b"123456789") == 0x29B1.
    """
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def encode_pgn1_from_bytes(raw: bytes) -> str:
    """Encode 23 raw bytes to canonical 'PGN1:<37 Crockford Base32 chars>'."""
    if len(raw) != PACKET_BYTES:
        raise PacketDecodeError(f"Expected {PACKET_BYTES} bytes, got {len(raw)}")
    val = int.from_bytes(raw, "big") << 1  # 185 bits (37 * 5)
    chars: list[str] = []
    for i in range(36, -1, -1):
        symbol = (val >> (i * 5)) & 0x1F
        chars.append(CROCKFORD_ALPHABET[symbol])
    return "PGN1:" + "".join(chars)


def decode_pgn1_to_bytes(text: str) -> bytes:
    """Decode 'PGN1:<37 Crockford Base32 chars>' into 23 raw bytes.

    Handles standard Crockford normalization (I/L->1, O->0), strips whitespace
    and hyphens, rejects invalid prefixes, lengths, characters, or trailing pad bit.
    """
    if not isinstance(text, str):
        raise PacketDecodeError("PGN1 input must be a string")
    cleaned = text.strip()
    if len(cleaned) < 5 or cleaned[:5].upper() != "PGN1:":
        raise PacketDecodeError("Missing required 'PGN1:' prefix")

    body = cleaned[5:].replace("-", "").replace(" ", "").replace("\t", "").replace("\r", "").replace("\n", "").upper()
    if len(body) != 37:
        raise PacketDecodeError(f"Expected 37 Crockford Base32 chars after PGN1:, got {len(body)}")

    val = 0
    for idx, ch in enumerate(body):
        digit = CROCKFORD_DECODE.get(ch)
        if digit is None:
            raise PacketDecodeError(f"Invalid Crockford Base32 character {ch!r} at position {idx}")
        val = (val << 5) | digit

    if val & 1:
        raise PacketDecodeError("Invalid non-zero trailing padding bit in PGN1 payload")

    return (val >> 1).to_bytes(PACKET_BYTES, "big")


def extract_pgn1_from_text(message: str) -> str:
    """Extract the first PGN1 token from an SMS or free-text message."""
    if not isinstance(message, str):
        raise PacketDecodeError("Message must be a string")
    match = _PGN1_EXTRACT_RE.search(message)
    if not match:
        raise PacketDecodeError("No PGN1 packet found in message")
    return match.group(1)


def _bits(val: int, start: int, end: int) -> int:
    """Extract inclusive MSB-first bit slice [start..end] from 184-bit integer."""
    width = end - start + 1
    shift = (PACKET_BITS - 1) - end
    return (val >> shift) & ((1 << width) - 1)


def compute_triage_score(
    *,
    urgency: int,
    medical: dict[str, str],
    hazards: dict[str, str],
    needs: dict[str, str],
    mobility: str,
    lift: str,
    floor: int | None,
    didnt_fit: bool,
) -> int:
    """Compute overflow-proof triage_score per SPEC.md §1.3.

    16384*urgency + 500*med_crit + 400*haz_crit + 300*need_crit
    + 450*is_trapped + 150*(lift_broken and floor>=3)
    + 100*(infant in {yes, critical}) + 50*didnt_fit
    """
    med_crit = sum(1 for v in medical.values() if v == "critical")
    haz_crit = sum(1 for v in hazards.values() if v == "critical")
    need_crit = sum(1 for v in needs.values() if v == "critical")
    is_trapped = 1 if mobility == "trapped" else 0
    lift_high_floor = 1 if (lift == "broken" and floor is not None and floor >= 3) else 0
    infant_present = 1 if medical.get("infant") in ("yes", "critical") else 0
    didnt_fit_int = 1 if didnt_fit else 0
    return (
        16384 * urgency
        + 500 * med_crit
        + 400 * haz_crit
        + 300 * need_crit
        + 450 * is_trapped
        + 150 * lift_high_floor
        + 100 * infant_present
        + 50 * didnt_fit_int
    )


def round_coarse_grid(lat: float | None, lon: float | None) -> tuple[float | None, float | None, str]:
    """Coarsen GPS coordinates to ~500m grid cells for redacted views & Gemini."""
    if lat is None or lon is None:
        return None, None, "unknown"
    # 0.005 deg latitude ≈ 555 m; 0.007 deg longitude at 52.5°N ≈ 475 m
    lat_r = round(round(lat / 0.005) * 0.005, 4)
    lon_r = round(round(lon / 0.007) * 0.007, 4)
    return lat_r, lon_r, f"{lat_r:.3f},{lon_r:.3f}"


@dataclass(frozen=True)
class DecodedPacket:
    packet_hash: str
    pgn1_text: str
    raw_hex: str
    version: int
    flags: int
    didnt_fit: bool
    sender_confirmed: bool
    ack_requested: bool
    low_confidence: bool
    time_code: int
    reported_at_unix: int | None
    reported_at_iso: str | None
    has_gps: bool
    lat: float | None
    lon: float | None
    lat_rounded: float | None
    lon_rounded: float | None
    grid_cell: str
    urgency: int
    people: int | None
    people_plus: bool
    medical: dict[str, str]
    hazards: dict[str, str]
    needs: dict[str, str]
    mobility: str
    floor: int | None
    building_part: str
    lift: str
    callback: bool
    sender_lang: str
    crc16: int
    triage_score: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def unpack_bytes(raw: bytes) -> DecodedPacket:
    """Unpack and strictly validate a 23-byte PacketV1 binary payload."""
    if not isinstance(raw, (bytes, bytearray)) or len(raw) != PACKET_BYTES:
        raise PacketDecodeError(
            f"PacketV1 must be exactly {PACKET_BYTES} bytes, got {len(raw) if isinstance(raw, (bytes, bytearray)) else type(raw).__name__}"
        )
    raw_bytes = bytes(raw)

    # Verify CRC-16/CCITT-FALSE first to immediately reject corrupted/tampered packets
    expected_crc = crc16_ccitt_false(raw_bytes[:21])
    actual_crc = (raw_bytes[21] << 8) | raw_bytes[22]
    if actual_crc != expected_crc:
        raise PacketDecodeError(
            f"CRC-16 mismatch: expected 0x{expected_crc:04X}, got 0x{actual_crc:04X}"
        )

    val = int.from_bytes(raw_bytes, "big")

    version = _bits(val, 0, 3)
    if version != 1:
        raise PacketDecodeError(f"Unsupported PacketV1 version: {version}")

    flags = _bits(val, 4, 7)
    didnt_fit = bool(_bits(val, 4, 4))
    sender_confirmed = bool(_bits(val, 5, 5))
    ack_requested = bool(_bits(val, 6, 6))
    low_confidence = bool(_bits(val, 7, 7))

    time_code = _bits(val, 8, 31)
    if time_code == 0:
        reported_at_unix = None
        reported_at_iso = None
    else:
        reported_at_unix = EPOCH_2026_UNIX + (time_code - 1) * 60
        reported_at_iso = datetime.fromtimestamp(reported_at_unix, tz=timezone.utc).isoformat()

    lat_q = _bits(val, 32, 55)
    lon_q = _bits(val, 56, 79)
    lat_unknown = lat_q == GPS_UNKNOWN
    lon_unknown = lon_q == GPS_UNKNOWN
    if lat_unknown != lon_unknown:
        raise PacketDecodeError("Invalid half-sentinel GPS coordinates (lat_q XOR lon_q is 0xFFFFFF)")

    if lat_unknown:
        has_gps = False
        lat = None
        lon = None
    else:
        has_gps = True
        lat = (lat_q / float(GPS_MAX_Q)) * 180.0 - 90.0
        lon = (lon_q / float(GPS_MAX_Q)) * 360.0 - 180.0

    lat_rounded, lon_rounded, grid_cell = round_coarse_grid(lat, lon)

    urgency = _bits(val, 80, 81)

    people_raw = _bits(val, 82, 85)
    if people_raw == 0:
        people = None
        people_plus = False
    else:
        people = people_raw
        people_plus = people_raw == 15

    medical: dict[str, str] = {}
    for i, key in enumerate(MEDICAL_KEYS):
        bit_start = 86 + i * 2
        medical[key] = TRI_STATE[_bits(val, bit_start, bit_start + 1)]

    hazards: dict[str, str] = {}
    for i, key in enumerate(HAZARD_KEYS):
        bit_start = 118 + i * 2
        hazards[key] = TRI_STATE[_bits(val, bit_start, bit_start + 1)]

    needs: dict[str, str] = {}
    for i, key in enumerate(NEED_KEYS):
        bit_start = 134 + i * 2
        needs[key] = TRI_STATE[_bits(val, bit_start, bit_start + 1)]

    mobility_code = _bits(val, 150, 152)
    mobility = MOBILITY_MAP.get(mobility_code)
    if mobility is None:
        raise PacketDecodeError(f"Reserved mobility enum value: {mobility_code}")

    floor_enc = _bits(val, 153, 158)
    if floor_enc == 0:
        floor = None
    elif floor_enc == 1:
        floor = -1
    elif floor_enc == 2:
        floor = 0
    else:
        floor = floor_enc - 2

    building_part_code = _bits(val, 159, 161)
    building_part = BUILDING_PART_MAP.get(building_part_code)
    if building_part is None:
        raise PacketDecodeError(f"Reserved building_part enum value: {building_part_code}")

    lift_code = _bits(val, 162, 163)
    lift = LIFT_MAP[lift_code]

    callback = bool(_bits(val, 164, 164))

    sender_lang_code = _bits(val, 165, 167)
    sender_lang = SENDER_LANG_MAP.get(sender_lang_code)
    if sender_lang is None:
        raise PacketDecodeError(f"Reserved sender_lang enum value: {sender_lang_code}")

    packet_hash = hashlib.sha256(raw_bytes).hexdigest()
    pgn1_text = encode_pgn1_from_bytes(raw_bytes)
    triage_score = compute_triage_score(
        urgency=urgency,
        medical=medical,
        hazards=hazards,
        needs=needs,
        mobility=mobility,
        lift=lift,
        floor=floor,
        didnt_fit=didnt_fit,
    )

    return DecodedPacket(
        packet_hash=packet_hash,
        pgn1_text=pgn1_text,
        raw_hex=raw_bytes.hex().upper(),
        version=version,
        flags=flags,
        didnt_fit=didnt_fit,
        sender_confirmed=sender_confirmed,
        ack_requested=ack_requested,
        low_confidence=low_confidence,
        time_code=time_code,
        reported_at_unix=reported_at_unix,
        reported_at_iso=reported_at_iso,
        has_gps=has_gps,
        lat=lat,
        lon=lon,
        lat_rounded=lat_rounded,
        lon_rounded=lon_rounded,
        grid_cell=grid_cell,
        urgency=urgency,
        people=people,
        people_plus=people_plus,
        medical=medical,
        hazards=hazards,
        needs=needs,
        mobility=mobility,
        floor=floor,
        building_part=building_part,
        lift=lift,
        callback=callback,
        sender_lang=sender_lang,
        crc16=actual_crc,
        triage_score=triage_score,
    )


def unpack_pgn1(text: str) -> DecodedPacket:
    """Decode and validate a PGN1:<37-char> string into a DecodedPacket."""
    return unpack_bytes(decode_pgn1_to_bytes(text))


def unpack_hex(hex_str: str) -> DecodedPacket:
    """Decode and validate a 46-char hex string into a DecodedPacket."""
    cleaned = hex_str.strip().replace(" ", "")
    try:
        raw = bytes.fromhex(cleaned)
    except ValueError as exc:
        raise PacketDecodeError(f"Invalid hex string: {exc}") from exc
    return unpack_bytes(raw)
