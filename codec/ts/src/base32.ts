import { PACKET_BYTE_LENGTH, PacketError } from "./types.js";

export const CROCKFORD_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ" as const;
export const PACKET_PREFIX = "PGN1:" as const;
export const PACKET_BASE32_LENGTH = 37 as const;
export const PACKET_TEXT_LENGTH = 42 as const; // "PGN1:" (5) + 37 Base32 chars

const DECODE_MAP: Record<string, number> = {};
for (let i = 0; i < CROCKFORD_ALPHABET.length; i++) {
  DECODE_MAP[CROCKFORD_ALPHABET[i]!] = i;
}
// Standard Crockford aliases
DECODE_MAP["O"] = 0;
DECODE_MAP["I"] = 1;
DECODE_MAP["L"] = 1;

/**
 * Deterministically advance a Crockford Base32 symbol to the next symbol in
 * the 32-character alphabet (prevents O->0 / I/L->1 alias no-ops).
 */
export function nextCrockfordSymbol(ch: string, step = 1): string {
  const upper = ch.toUpperCase();
  const normalized =
    upper === "O" ? "0" : upper === "I" || upper === "L" ? "1" : upper;
  const idx = CROCKFORD_ALPHABET.indexOf(normalized);
  if (idx < 0) {
    throw new PacketError("INVALID_BASE32", `Not a Crockford Base32 symbol: "${ch}"`);
  }
  const nextIdx = (((idx + step) % 32) + 32) % 32;
  return CROCKFORD_ALPHABET[nextIdx]!;
}

/**
 * Returns the 0..22 byte indices overlapped by Crockford Base32 character `charIndex` (0..36).
 */
export function base32CharToByteIndices(charIndex: number): number[] {
  if (!Number.isInteger(charIndex) || charIndex < 0 || charIndex >= PACKET_BASE32_LENGTH) {
    return [];
  }
  const startBit = charIndex * 5;
  const endBit = Math.min(startBit + 4, 183);
  const firstByte = Math.floor(startBit / 8);
  const lastByte = Math.floor(endBit / 8);
  return firstByte === lastByte ? [firstByte] : [firstByte, lastByte];
}

export function encodePacketBase32(bytes: Uint8Array): string {
  if (bytes.length !== PACKET_BYTE_LENGTH) {
    throw new PacketError(
      "INVALID_LENGTH",
      `Expected ${PACKET_BYTE_LENGTH} bytes, got ${bytes.length}`
    );
  }
  let val = 0n;
  for (let i = 0; i < PACKET_BYTE_LENGTH; i++) {
    val = (val << 8n) | BigInt(bytes[i]!);
  }
  const shifted = val << 1n; // 185 bits (37 * 5)
  let out = "";
  for (let i = PACKET_BASE32_LENGTH - 1; i >= 0; i--) {
    const idx = Number((shifted >> BigInt(i * 5)) & 31n);
    out += CROCKFORD_ALPHABET[idx]!;
  }
  return out;
}

export function encodePacketText(bytes: Uint8Array): string {
  return `${PACKET_PREFIX}${encodePacketBase32(bytes)}`;
}

export function extractPacketTextFromInput(input: string): string {
  const trimmed = input.trim();
  const idx = trimmed.toUpperCase().indexOf(PACKET_PREFIX);
  if (idx >= 0) {
    const candidate = trimmed.slice(idx, idx + PACKET_TEXT_LENGTH);
    return candidate.toUpperCase();
  }
  return trimmed.toUpperCase();
}

export function decodePacketTextToBytes(text: string): Uint8Array {
  const trimmed = text.trim().toUpperCase();
  if (!trimmed.startsWith(PACKET_PREFIX)) {
    throw new PacketError("INVALID_PREFIX", `Packet text must start with "${PACKET_PREFIX}"`);
  }
  const body = trimmed.slice(PACKET_PREFIX.length);
  if (body.length !== PACKET_BASE32_LENGTH) {
    throw new PacketError(
      "INVALID_LENGTH",
      `Expected ${PACKET_BASE32_LENGTH} Base32 symbols after ${PACKET_PREFIX}, got ${body.length}`
    );
  }

  let acc = 0n;
  for (let i = 0; i < PACKET_BASE32_LENGTH; i++) {
    const ch = body[i]!;
    const v = DECODE_MAP[ch];
    if (v === undefined) {
      throw new PacketError(
        "INVALID_BASE32",
        `Invalid Crockford Base32 character "${ch}" at position ${i}`
      );
    }
    acc = (acc << 5n) | BigInt(v);
  }

  if ((acc & 1n) !== 0n) {
    throw new PacketError(
      "INVALID_TRAILING_BIT",
      "Non-zero trailing padding bit in 37-symbol Crockford Base32 payload"
    );
  }

  const raw184 = acc >> 1n;
  const out = new Uint8Array(PACKET_BYTE_LENGTH);
  for (let i = PACKET_BYTE_LENGTH - 1; i >= 0; i--) {
    const shift = BigInt((PACKET_BYTE_LENGTH - 1 - i) * 8);
    out[i] = Number((raw184 >> shift) & 0xffn);
  }
  return out;
}
