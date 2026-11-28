import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import {
  CROCKFORD_ALPHABET,
  EPOCH_UNIX_S,
  HAZARD_SCHEMA_KEYS,
  MEDICAL_SCHEMA_KEYS,
  NEED_SCHEMA_KEYS,
  PACKET_BYTE_LENGTH,
  PacketError,
  base32CharToByteIndices,
  bytesToHex,
  crc16CcittFalse,
  decodePacket,
  decodePacketTextToBytes,
  encodePacket,
  encodePacketText,
  hexToBytes,
  nextCrockfordSymbol,
  packPacketV1,
  parseAndValidateExtraction,
  parseStrictJson,
  triageScore,
  unpackPacketV1,
  type PacketV1,
} from "../src/index.js";

const OLENA_HEX = "14001861CA9AF8897928D300000202000203010C237585";
const OLENA_TEXT = "PGN1:2G01GREAKBW8JY98TC0000G20010608C4DTRA";

const OLENA_PACKET: PacketV1 = {
  version: 1,
  flags: {
    didnt_fit: false,
    sender_confirmed: true,
    ack_requested: false,
    low_confidence: false,
  },
  timestamp_unix_s: EPOCH_UNIX_S + (6241 - 1) * 60,
  lat: 52.4569,
  lon: 13.3218,
  urgency: 3,
  people: 4,
  medical: {
    insulin: "critical",
    infant: "yes",
  },
  hazards: {
    cold: "yes",
  },
  needs: {
    heat: "yes",
    medication: "critical",
  },
  mobility: "needs_help",
  floor: 4,
  building_part: "unknown",
  lift: "broken",
  callback: false,
  sender_lang: "uk",
};

describe("CRC-16/CCITT-FALSE", () => {
  it("matches the standard check value 0x29B1 for '123456789'", () => {
    const bytes = new TextEncoder().encode("123456789");
    expect(crc16CcittFalse(bytes)).toBe(0x29b1);
  });
});

describe("Olena Golden Vector (SPEC.md §1.3)", () => {
  it("packs Olena to exact 23-byte hex and 42-char PGN1 Crockford Base32", () => {
    const encoded = encodePacket(OLENA_PACKET);
    expect(encoded.bytes.length).toBe(PACKET_BYTE_LENGTH);
    expect(encoded.hex).toBe(OLENA_HEX);
    expect(encoded.text).toBe(OLENA_TEXT);
    expect(encoded.text.length).toBe(42);
  });

  it("unpacks Olena text and hex to identical canonical fields", () => {
    const { packet, hex } = decodePacket(OLENA_TEXT);
    expect(hex).toBe(OLENA_HEX);
    expect(packet.version).toBe(1);
    expect(packet.flags).toEqual({
      didnt_fit: false,
      sender_confirmed: true,
      ack_requested: false,
      low_confidence: false,
    });
    expect(packet.timestamp_unix_s).toBe(1767600000);
    expect(packet.lat).toBeCloseTo(52.4569, 4);
    expect(packet.lon).toBeCloseTo(13.3218, 4);
    expect(packet.urgency).toBe(3);
    expect(packet.people).toBe(4);
    expect(packet.medical).toEqual({ insulin: "critical", infant: "yes" });
    expect(packet.hazards).toEqual({ cold: "yes" });
    expect(packet.needs).toEqual({ heat: "yes", medication: "critical" });
    expect(packet.mobility).toBe("needs_help");
    expect(packet.floor).toBe(4);
    expect(packet.building_part).toBe("unknown");
    expect(packet.lift).toBe("broken");
    expect(packet.callback).toBe(false);
    expect(packet.sender_lang).toBe("uk");
  });

  it("computes Olena triageScore accurately", () => {
    // 16384*3 + 500*1 (insulin crit) + 400*0 + 300*1 (med crit) + 450*0 + 150*1 (broken & floor>=3) + 100*1 (infant yes) + 50*0
    expect(triageScore(OLENA_PACKET)).toBe(49152 + 500 + 300 + 150 + 100);
  });
});

describe("Tamper detection across ALL 37 Base32 character positions", () => {
  it("catches every single-character step via nextCrockfordSymbol", () => {
    const body = OLENA_TEXT.slice(5);
    expect(body.length).toBe(37);
    for (let i = 0; i < 37; i++) {
      const nextCh = nextCrockfordSymbol(body[i]!);
      expect(nextCh).not.toBe(body[i]!);
      expect(CROCKFORD_ALPHABET.includes(nextCh)).toBe(true);
      const tampered = "PGN1:" + body.slice(0, i) + nextCh + body.slice(i + 1);
      expect(() => decodePacket(tampered)).toThrow(PacketError);
      const touched = base32CharToByteIndices(i);
      expect(touched.length).toBeGreaterThanOrEqual(1);
      expect(touched.every((b) => b >= 0 && b <= 22)).toBe(true);
    }
  });
});

describe("Wire validation & rejection rules", () => {
  function reSeal(mutated: Uint8Array): Uint8Array {
    const copy = new Uint8Array(mutated);
    const crc = crc16CcittFalse(copy.subarray(0, 21));
    copy[21] = (crc >> 8) & 0xff;
    copy[22] = crc & 0xff;
    return copy;
  }

  it("rejects version !== 1", () => {
    const bytes = hexToBytes(OLENA_HEX);
    bytes[0] = (2 << 4) | (bytes[0]! & 0x0f);
    expect(() => unpackPacketV1(reSeal(bytes))).toThrowError(/Unsupported PacketV1 version/);
  });

  it("rejects half-GPS sentinel on pack and unpack", () => {
    expect(() =>
      packPacketV1({ ...OLENA_PACKET, lat: 52.5, lon: null })
    ).toThrowError(/Both lat and lon/);

    const bytes = hexToBytes(OLENA_HEX);
    // Set lat_q (bytes 4..6) to 0xFFFFFF while lon_q remains valid
    bytes[4] = 0xff;
    bytes[5] = 0xff;
    bytes[6] = 0xff;
    expect(() => unpackPacketV1(reSeal(bytes))).toThrowError(/Half-sentinel GPS/);
  });

  it("rejects reserved mobility (6, 7), building_part (6, 7), and sender_lang (7)", () => {
    // mobility is bits 150..152 -> byte 18 bits [6..7] and byte 19 bit [0]
    const bMob = hexToBytes(OLENA_HEX);
    bMob[18] = (bMob[18]! & 0xfc) | 0x03; // 11x -> 6 or 7
    expect(() => unpackPacketV1(reSeal(bMob))).toThrowError(/Reserved mobility/);

    // building_part is bits 159..161 -> byte 19 bit [7] and byte 20 bits [0..1]
    const bPart = hexToBytes(OLENA_HEX);
    bPart[19] = bPart[19]! | 0x01; // MSB = 1
    bPart[20] = (bPart[20]! & 0x3f) | 0x80; // next 2 bits = 10 -> 0b110 = 6
    expect(() => unpackPacketV1(reSeal(bPart))).toThrowError(/Reserved building_part/);

    // sender_lang is bits 165..167 -> byte 20 bits [5..7]
    const bLang = hexToBytes(OLENA_HEX);
    bLang[20] = (bLang[20]! & 0xf8) | 0x07;
    expect(() => unpackPacketV1(reSeal(bLang))).toThrowError(/Reserved sender_lang/);
  });

  it("rejects CRC mismatch and non-zero trailing Base32 bit", () => {
    const bytes = hexToBytes(OLENA_HEX);
    bytes[22] = bytes[22]! ^ 0x01;
    expect(() => unpackPacketV1(bytes)).toThrowError(/CRC-16 mismatch/);

    // Last char of OLENA_TEXT is 'A' (index 10, even -> bit0=0). 'B' (index 11, odd -> bit0=1)
    const badPad = OLENA_TEXT.slice(0, -1) + "B";
    expect(() => decodePacketTextToBytes(badPad)).toThrowError(/trailing padding bit/);
  });

  it("enforces overflow-proof triageScore ordering (max secondary 14350 < 16384)", () => {
    const maxUrgency2: PacketV1 = {
      ...OLENA_PACKET,
      urgency: 2,
      flags: { ...OLENA_PACKET.flags, didnt_fit: true },
      medical: Object.fromEntries(MEDICAL_SCHEMA_KEYS.map((k) => [k, "critical"])),
      hazards: Object.fromEntries(HAZARD_SCHEMA_KEYS.map((k) => [k, "critical"])),
      needs: Object.fromEntries(NEED_SCHEMA_KEYS.map((k) => [k, "critical"])),
      mobility: "trapped",
      floor: 10,
      lift: "broken",
    };
    const minUrgency3: PacketV1 = {
      version: 1,
      flags: {
        didnt_fit: false,
        sender_confirmed: false,
        ack_requested: false,
        low_confidence: false,
      },
      timestamp_unix_s: null,
      lat: null,
      lon: null,
      urgency: 3,
      people: null,
      medical: {},
      hazards: {},
      needs: {},
      mobility: "unknown",
      floor: null,
      building_part: "unknown",
      lift: "unknown",
      callback: false,
      sender_lang: "unknown",
    };
    expect(triageScore(maxUrgency2) - 16384 * 2).toBe(14350);
    expect(triageScore(maxUrgency2)).toBeLessThan(triageScore(minUrgency3));
  });
});

describe("Strict JSON & Schema validation", () => {
  it("rejects duplicate JSON keys at root and nested maps", () => {
    expect(() => parseStrictJson('{"a": 1, "a": 2}')).toThrowError(/Duplicate JSON key/);
    expect(() =>
      parseStrictJson('{"medical": {"insulin": "yes", "insulin": "critical"}}')
    ).toThrowError(/Duplicate JSON key/);
  });

  it("rejects literal 'unknown' inside medical/hazards/needs maps", () => {
    const bad = JSON.stringify({
      people: 1,
      medical: { insulin: "unknown" },
      hazards: {},
      needs: {},
      mobility: "ok",
      floor: 1,
      building_part: "front",
      lift: "working",
      didnt_fit: false,
      urgency: 0,
    });
    expect(() => parseAndValidateExtraction(bad)).toThrowError(/Invalid value "unknown"/);
  });

  it("verifies codec/extraction.schema.json exact 10-key order and alphabetical sub-keys", () => {
    const schemaPath = resolve(__dirname, "../../extraction.schema.json");
    const schema = JSON.parse(readFileSync(schemaPath, "utf8")) as {
      required: string[];
      additionalProperties: boolean;
      properties: Record<
        string,
        {
          additionalProperties?: boolean;
          properties?: Record<string, { enum?: string[] }>;
        }
      >;
    };
    const expectedRoot = [
      "people",
      "medical",
      "hazards",
      "needs",
      "mobility",
      "floor",
      "building_part",
      "lift",
      "didnt_fit",
      "urgency",
    ];
    expect(schema.required).toEqual(expectedRoot);
    expect(Object.keys(schema.properties)).toEqual(expectedRoot);
    expect(schema.additionalProperties).toBe(false);

    expect(Object.keys(schema.properties.medical!.properties!)).toEqual([...MEDICAL_SCHEMA_KEYS]);
    expect(Object.keys(schema.properties.hazards!.properties!)).toEqual([...HAZARD_SCHEMA_KEYS]);
    expect(Object.keys(schema.properties.needs!.properties!)).toEqual([...NEED_SCHEMA_KEYS]);

    for (const mapName of ["medical", "hazards", "needs"] as const) {
      expect(schema.properties[mapName]!.additionalProperties).toBe(false);
      for (const prop of Object.values(schema.properties[mapName]!.properties!)) {
        expect(prop.enum).toEqual(["no", "yes", "critical"]);
      }
    }
  });

  it("round-trips all 200 generated golden vectors cleanly", () => {
    const vectorsPath = resolve(__dirname, "../../golden_vectors.json");
    const raw = JSON.parse(readFileSync(vectorsPath, "utf8")) as {
      count: number;
      vectors: Array<{
        id: string;
        hex: string;
        text: string;
        packet_hash: string;
        triage_score: number;
        expected: PacketV1;
      }>;
    };
    expect(raw.count).toBe(200);
    expect(raw.vectors.length).toBe(200);
    expect(raw.vectors[0]!.hex).toBe(OLENA_HEX);
    expect(raw.vectors[0]!.text).toBe(OLENA_TEXT);

    for (const v of raw.vectors) {
      const decoded = decodePacket(v.text);
      expect(decoded.hex).toBe(v.hex);
      expect(decoded.packet).toEqual(v.expected);
      expect(triageScore(decoded.packet)).toBe(v.triage_score);
      const reEncoded = encodePacketText(packPacketV1(decoded.packet));
      expect(reEncoded).toBe(v.text);
      expect(bytesToHex(packPacketV1(decoded.packet))).toBe(v.hex);
    }
  });
});
