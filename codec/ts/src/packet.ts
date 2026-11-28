import { crc16CcittFalse } from "./crc16.js";
import { decodePacketTextToBytes, encodePacketText } from "./base32.js";
import {
  BUILDING_PART_VALUES,
  EPOCH_UNIX_S,
  GPS_MAX_QUANT,
  GPS_UNKNOWN,
  HAZARD_WIRE_KEYS,
  LIFT_VALUES,
  MEDICAL_WIRE_KEYS,
  MOBILITY_VALUES,
  NEED_WIRE_KEYS,
  PACKET_BYTE_LENGTH,
  PACKET_VERSION,
  SENDER_LANG_VALUES,
  TIME_UNKNOWN,
  PacketError,
  type BuildingPart,
  type ExtractionV1,
  type Lift,
  type Mobility,
  type PacketV1,
  type SenderLang,
  type SparseLevel,
  type SparseMap,
  type Urgency,
} from "./types.js";

function encodeTwoBit(level: SparseLevel | undefined): number {
  if (level === undefined) return 0;
  if (level === "no") return 1;
  if (level === "yes") return 2;
  if (level === "critical") return 3;
  throw new PacketError("INVALID_ENUM", `Invalid 2-bit map level: "${String(level)}"`);
}

function decodeTwoBit(code: number): SparseLevel | undefined {
  if (code === 0) return undefined;
  if (code === 1) return "no";
  if (code === 2) return "yes";
  if (code === 3) return "critical";
  throw new PacketError("INVALID_ENUM", `Invalid 2-bit code: ${code}`);
}

export function encodeTimeCode(timestampUnixS: number | null): number {
  if (timestampUnixS === null) return TIME_UNKNOWN;
  if (!Number.isFinite(timestampUnixS)) {
    throw new PacketError("OUT_OF_RANGE", `Invalid timestamp: ${timestampUnixS}`);
  }
  const code = 1 + Math.floor((timestampUnixS - EPOCH_UNIX_S) / 60);
  if (code < 1 || code > 0xffffff) {
    throw new PacketError(
      "OUT_OF_RANGE",
      `time_code ${code} out of range 1..16777215 for unix_s=${timestampUnixS}`
    );
  }
  return code;
}

export function decodeTimeCode(timeCode: number): number | null {
  if (timeCode === TIME_UNKNOWN) return null;
  if (!Number.isInteger(timeCode) || timeCode < 1 || timeCode > 0xffffff) {
    throw new PacketError("OUT_OF_RANGE", `Invalid time_code: ${timeCode}`);
  }
  return EPOCH_UNIX_S + (timeCode - 1) * 60;
}

export function encodeLatQ(lat: number | null): number {
  if (lat === null) return GPS_UNKNOWN;
  if (!Number.isFinite(lat) || lat < -90 || lat > 90) {
    throw new PacketError("OUT_OF_RANGE", `Latitude out of range [-90, 90]: ${lat}`);
  }
  const q = Math.floor(((lat + 90.0) / 180.0) * GPS_MAX_QUANT + 0.5);
  return Math.max(0, Math.min(GPS_MAX_QUANT, q));
}

export function encodeLonQ(lon: number | null): number {
  if (lon === null) return GPS_UNKNOWN;
  if (!Number.isFinite(lon) || lon < -180 || lon > 180) {
    throw new PacketError("OUT_OF_RANGE", `Longitude out of range [-180, 180]: ${lon}`);
  }
  const q = Math.floor(((lon + 180.0) / 360.0) * GPS_MAX_QUANT + 0.5);
  return Math.max(0, Math.min(GPS_MAX_QUANT, q));
}

export function decodeLatQ(latQ: number): number | null {
  if (latQ === GPS_UNKNOWN) return null;
  return (latQ / GPS_MAX_QUANT) * 180.0 - 90.0;
}

export function decodeLonQ(lonQ: number): number | null {
  if (lonQ === GPS_UNKNOWN) return null;
  return (lonQ / GPS_MAX_QUANT) * 360.0 - 180.0;
}

export function encodeFloor(floor: number | null): number {
  if (floor === null) return 0;
  if (!Number.isInteger(floor) || floor < -1 || floor > 61) {
    throw new PacketError("OUT_OF_RANGE", `Floor out of range [-1, 61]: ${floor}`);
  }
  return floor + 2;
}

export function decodeFloor(floorEnc: number): number | null {
  if (floorEnc === 0) return null;
  if (!Number.isInteger(floorEnc) || floorEnc < 1 || floorEnc > 63) {
    throw new PacketError("OUT_OF_RANGE", `Invalid floor_enc: ${floorEnc}`);
  }
  return floorEnc - 2;
}

function packField(
  acc: bigint,
  bitStart: number,
  bitEnd: number,
  value: number
): bigint {
  const width = bitEnd - bitStart + 1;
  const maxVal = (1 << width) - 1;
  if (!Number.isInteger(value) || value < 0 || value > maxVal) {
    throw new PacketError(
      "OUT_OF_RANGE",
      `Value ${value} does not fit in bits ${bitStart}..${bitEnd} (width ${width})`
    );
  }
  const shift = BigInt(184 - 1 - bitEnd);
  return acc | (BigInt(value) << shift);
}

function readBits(val: bigint, bitStart: number, bitEnd: number): number {
  const width = bitEnd - bitStart + 1;
  const shift = BigInt(184 - 1 - bitEnd);
  const mask = (1n << BigInt(width)) - 1n;
  return Number((val >> shift) & mask);
}

/**
 * Canonical BigInt MSB-first packer for 184-bit (23-byte) PacketV1.
 */
export function packPacketV1(packet: PacketV1): Uint8Array {
  if (packet.version !== PACKET_VERSION) {
    throw new PacketError(
      "UNSUPPORTED_VERSION",
      `Unsupported packet version: ${String(packet.version)}`
    );
  }

  const latNull = packet.lat === null;
  const lonNull = packet.lon === null;
  if (latNull !== lonNull) {
    throw new PacketError(
      "HALF_GPS_SENTINEL",
      "Both lat and lon must be known or both null"
    );
  }

  if (
    packet.people !== null &&
    (!Number.isInteger(packet.people) || packet.people < 1 || packet.people > 15)
  ) {
    throw new PacketError(
      "OUT_OF_RANGE",
      `people must be null or integer 1..15, got ${String(packet.people)}`
    );
  }

  if (!Number.isInteger(packet.urgency) || packet.urgency < 0 || packet.urgency > 3) {
    throw new PacketError(
      "OUT_OF_RANGE",
      `urgency must be 0..3, got ${String(packet.urgency)}`
    );
  }

  const mobilityIdx = MOBILITY_VALUES.indexOf(packet.mobility);
  if (mobilityIdx < 0) {
    throw new PacketError("INVALID_ENUM", `Invalid mobility: "${String(packet.mobility)}"`);
  }

  const buildingPartIdx = BUILDING_PART_VALUES.indexOf(packet.building_part);
  if (buildingPartIdx < 0) {
    throw new PacketError(
      "INVALID_ENUM",
      `Invalid building_part: "${String(packet.building_part)}"`
    );
  }

  const liftIdx = LIFT_VALUES.indexOf(packet.lift);
  if (liftIdx < 0) {
    throw new PacketError("INVALID_ENUM", `Invalid lift: "${String(packet.lift)}"`);
  }

  const langIdx = SENDER_LANG_VALUES.indexOf(packet.sender_lang);
  if (langIdx < 0) {
    throw new PacketError(
      "INVALID_ENUM",
      `Invalid sender_lang: "${String(packet.sender_lang)}"`
    );
  }

  let bits = 0n;
  bits = packField(bits, 0, 3, PACKET_VERSION);
  bits = packField(bits, 4, 4, packet.flags.didnt_fit ? 1 : 0);
  bits = packField(bits, 5, 5, packet.flags.sender_confirmed ? 1 : 0);
  bits = packField(bits, 6, 6, packet.flags.ack_requested ? 1 : 0);
  bits = packField(bits, 7, 7, packet.flags.low_confidence ? 1 : 0);

  bits = packField(bits, 8, 31, encodeTimeCode(packet.timestamp_unix_s));
  bits = packField(bits, 32, 55, encodeLatQ(packet.lat));
  bits = packField(bits, 56, 79, encodeLonQ(packet.lon));

  bits = packField(bits, 80, 81, packet.urgency);
  bits = packField(bits, 82, 85, packet.people === null ? 0 : packet.people);

  for (let i = 0; i < MEDICAL_WIRE_KEYS.length; i++) {
    const key = MEDICAL_WIRE_KEYS[i]!;
    bits = packField(bits, 86 + i * 2, 87 + i * 2, encodeTwoBit(packet.medical[key]));
  }
  for (let i = 0; i < HAZARD_WIRE_KEYS.length; i++) {
    const key = HAZARD_WIRE_KEYS[i]!;
    bits = packField(bits, 118 + i * 2, 119 + i * 2, encodeTwoBit(packet.hazards[key]));
  }
  for (let i = 0; i < NEED_WIRE_KEYS.length; i++) {
    const key = NEED_WIRE_KEYS[i]!;
    bits = packField(bits, 134 + i * 2, 135 + i * 2, encodeTwoBit(packet.needs[key]));
  }

  bits = packField(bits, 150, 152, mobilityIdx);
  bits = packField(bits, 153, 158, encodeFloor(packet.floor));
  bits = packField(bits, 159, 161, buildingPartIdx);
  bits = packField(bits, 162, 163, liftIdx);
  bits = packField(bits, 164, 164, packet.callback ? 1 : 0);
  bits = packField(bits, 165, 167, langIdx);

  const bytes = new Uint8Array(PACKET_BYTE_LENGTH);
  for (let i = 0; i < 21; i++) {
    const shift = BigInt((PACKET_BYTE_LENGTH - 1 - i) * 8);
    bytes[i] = Number((bits >> shift) & 0xffn);
  }

  const crc = crc16CcittFalse(bytes.subarray(0, 21));
  bytes[21] = (crc >> 8) & 0xff;
  bytes[22] = crc & 0xff;
  return bytes;
}

/**
 * Canonical BigInt MSB-first unpacker for 184-bit (23-byte) PacketV1.
 * Verifies CRC-16/CCITT-FALSE, version=1, half-GPS sentinel, and reserved enum values.
 */
export function unpackPacketV1(bytes: Uint8Array): PacketV1 {
  if (bytes.length !== PACKET_BYTE_LENGTH) {
    throw new PacketError(
      "INVALID_LENGTH",
      `Expected ${PACKET_BYTE_LENGTH} bytes, got ${bytes.length}`
    );
  }

  const expectedCrc = crc16CcittFalse(bytes.subarray(0, 21));
  const actualCrc = ((bytes[21]! & 0xff) << 8) | (bytes[22]! & 0xff);
  if (expectedCrc !== actualCrc) {
    throw new PacketError(
      "CRC_MISMATCH",
      `CRC-16 mismatch: expected 0x${expectedCrc.toString(16).padStart(4, "0")}, got 0x${actualCrc.toString(16).padStart(4, "0")}`
    );
  }

  let val = 0n;
  for (let i = 0; i < PACKET_BYTE_LENGTH; i++) {
    val = (val << 8n) | BigInt(bytes[i]!);
  }

  const version = readBits(val, 0, 3);
  if (version !== PACKET_VERSION) {
    throw new PacketError(
      "UNSUPPORTED_VERSION",
      `Unsupported PacketV1 version: ${version}`
    );
  }

  const flags = {
    didnt_fit: readBits(val, 4, 4) === 1,
    sender_confirmed: readBits(val, 5, 5) === 1,
    ack_requested: readBits(val, 6, 6) === 1,
    low_confidence: readBits(val, 7, 7) === 1,
  };

  const timeCode = readBits(val, 8, 31);
  const latQ = readBits(val, 32, 55);
  const lonQ = readBits(val, 56, 79);

  if ((latQ === GPS_UNKNOWN) !== (lonQ === GPS_UNKNOWN)) {
    throw new PacketError(
      "HALF_GPS_SENTINEL",
      `Half-sentinel GPS rejected (lat_q=0x${latQ.toString(16)}, lon_q=0x${lonQ.toString(16)})`
    );
  }

  const urgency = readBits(val, 80, 81) as Urgency;
  const peopleRaw = readBits(val, 82, 85);
  const people = peopleRaw === 0 ? null : peopleRaw;

  const medical: SparseMap<(typeof MEDICAL_WIRE_KEYS)[number]> = {};
  for (let i = 0; i < MEDICAL_WIRE_KEYS.length; i++) {
    const lvl = decodeTwoBit(readBits(val, 86 + i * 2, 87 + i * 2));
    if (lvl !== undefined) medical[MEDICAL_WIRE_KEYS[i]!] = lvl;
  }

  const hazards: SparseMap<(typeof HAZARD_WIRE_KEYS)[number]> = {};
  for (let i = 0; i < HAZARD_WIRE_KEYS.length; i++) {
    const lvl = decodeTwoBit(readBits(val, 118 + i * 2, 119 + i * 2));
    if (lvl !== undefined) hazards[HAZARD_WIRE_KEYS[i]!] = lvl;
  }

  const needs: SparseMap<(typeof NEED_WIRE_KEYS)[number]> = {};
  for (let i = 0; i < NEED_WIRE_KEYS.length; i++) {
    const lvl = decodeTwoBit(readBits(val, 134 + i * 2, 135 + i * 2));
    if (lvl !== undefined) needs[NEED_WIRE_KEYS[i]!] = lvl;
  }

  const mobilityIdx = readBits(val, 150, 152);
  if (mobilityIdx >= MOBILITY_VALUES.length) {
    throw new PacketError("INVALID_ENUM", `Reserved mobility code rejected: ${mobilityIdx}`);
  }
  const mobility = MOBILITY_VALUES[mobilityIdx] as Mobility;

  const floor = decodeFloor(readBits(val, 153, 158));

  const buildingPartIdx = readBits(val, 159, 161);
  if (buildingPartIdx >= BUILDING_PART_VALUES.length) {
    throw new PacketError(
      "INVALID_ENUM",
      `Reserved building_part code rejected: ${buildingPartIdx}`
    );
  }
  const building_part = BUILDING_PART_VALUES[buildingPartIdx] as BuildingPart;

  const liftIdx = readBits(val, 162, 163);
  const lift = LIFT_VALUES[liftIdx] as Lift;

  const callback = readBits(val, 164, 164) === 1;

  const langIdx = readBits(val, 165, 167);
  if (langIdx >= SENDER_LANG_VALUES.length) {
    throw new PacketError("INVALID_ENUM", `Reserved sender_lang code rejected: ${langIdx}`);
  }
  const sender_lang = SENDER_LANG_VALUES[langIdx] as SenderLang;

  return {
    version: 1,
    flags,
    timestamp_unix_s: decodeTimeCode(timeCode),
    lat: decodeLatQ(latQ),
    lon: decodeLonQ(lonQ),
    urgency,
    people,
    medical,
    hazards,
    needs,
    mobility,
    floor,
    building_part,
    lift,
    callback,
    sender_lang,
  };
}

/**
 * Overflow-proof triage score matching SPEC.md §1.3 exactly:
 *   16384*urgency + 500*med_crit + 400*haz_crit + 300*need_crit
 *   + 450*is_trapped + 150*(lift_broken & floor>=3)
 *   + 100*(infant in yes|crit) + 50*didnt_fit
 * Secondary max = 14,350 < 16,384.
 */
export function triageScore(packet: PacketV1): number {
  let medCrit = 0;
  for (const key of MEDICAL_WIRE_KEYS) {
    if (packet.medical[key] === "critical") medCrit++;
  }
  let hazCrit = 0;
  for (const key of HAZARD_WIRE_KEYS) {
    if (packet.hazards[key] === "critical") hazCrit++;
  }
  let needCrit = 0;
  for (const key of NEED_WIRE_KEYS) {
    if (packet.needs[key] === "critical") needCrit++;
  }

  const isTrapped = packet.mobility === "trapped" ? 1 : 0;
  const liftBrokenHigh =
    packet.lift === "broken" && packet.floor !== null && packet.floor >= 3 ? 1 : 0;
  const hasInfant =
    packet.medical.infant === "yes" || packet.medical.infant === "critical" ? 1 : 0;
  const didntFit = packet.flags.didnt_fit ? 1 : 0;

  return (
    16384 * packet.urgency +
    500 * medCrit +
    400 * hazCrit +
    300 * needCrit +
    450 * isTrapped +
    150 * liftBrokenHigh +
    100 * hasInfant +
    50 * didntFit
  );
}

export function bytesToHex(bytes: Uint8Array): string {
  let out = "";
  for (let i = 0; i < bytes.length; i++) {
    out += bytes[i]!.toString(16).padStart(2, "0").toUpperCase();
  }
  return out;
}

export function hexToBytes(hex: string): Uint8Array {
  const clean = hex.replace(/\s+/g, "");
  if (clean.length % 2 !== 0 || !/^[0-9a-fA-F]*$/.test(clean)) {
    throw new PacketError("INVALID_LENGTH", "Invalid hex string");
  }
  const out = new Uint8Array(clean.length / 2);
  for (let i = 0; i < out.length; i++) {
    out[i] = parseInt(clean.slice(i * 2, i * 2 + 2), 16);
  }
  return out;
}

export function encodePacket(packet: PacketV1): {
  bytes: Uint8Array;
  hex: string;
  text: string;
} {
  const bytes = packPacketV1(packet);
  return {
    bytes,
    hex: bytesToHex(bytes),
    text: encodePacketText(bytes),
  };
}

export function decodePacket(text: string): {
  packet: PacketV1;
  bytes: Uint8Array;
  hex: string;
} {
  const bytes = decodePacketTextToBytes(text);
  const packet = unpackPacketV1(bytes);
  return {
    packet,
    bytes,
    hex: bytesToHex(bytes),
  };
}

export interface PacketMeta {
  timestamp_unix_s?: number | null;
  lat?: number | null;
  lon?: number | null;
  sender_confirmed?: boolean;
  ack_requested?: boolean;
  low_confidence?: boolean;
  callback?: boolean;
  sender_lang?: SenderLang;
}

export function extractionToPacket(
  extraction: ExtractionV1,
  meta: PacketMeta = {}
): PacketV1 {
  return {
    version: 1,
    flags: {
      didnt_fit: extraction.didnt_fit,
      sender_confirmed: meta.sender_confirmed ?? false,
      ack_requested: meta.ack_requested ?? false,
      low_confidence: meta.low_confidence ?? false,
    },
    timestamp_unix_s: meta.timestamp_unix_s ?? null,
    lat: meta.lat ?? null,
    lon: meta.lon ?? null,
    urgency: extraction.urgency,
    people: extraction.people,
    medical: { ...extraction.medical },
    hazards: { ...extraction.hazards },
    needs: { ...extraction.needs },
    mobility: extraction.mobility,
    floor: extraction.floor,
    building_part: extraction.building_part,
    lift: extraction.lift,
    callback: meta.callback ?? false,
    sender_lang: meta.sender_lang ?? "unknown",
  };
}

export function packetToExtraction(packet: PacketV1): ExtractionV1 {
  return {
    people: packet.people,
    medical: { ...packet.medical },
    hazards: { ...packet.hazards },
    needs: { ...packet.needs },
    mobility: packet.mobility,
    floor: packet.floor,
    building_part: packet.building_part,
    lift: packet.lift,
    didnt_fit: packet.flags.didnt_fit,
    urgency: packet.urgency,
  };
}
