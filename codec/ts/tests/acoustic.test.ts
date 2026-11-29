import { createRequire } from "node:module";
import { describe, expect, it } from "vitest";
import {
  PACKET_BYTE_LENGTH,
  bytesToHex,
  crc16CcittFalse,
  decodePacket,
  encodePacketText,
  hexToBytes,
} from "../src/index.js";

const require = createRequire(import.meta.url);
const ggwaveFactory = require("ggwave") as () => Promise<{
  getDefaultParameters: () => Record<string, unknown>;
  ProtocolId: {
    GGWAVE_PROTOCOL_AUDIBLE_FAST: unknown;
    GGWAVE_PROTOCOL_AUDIBLE_FASTEST: unknown;
  };
  init: (params: Record<string, unknown>) => number;
  free: (instance: number) => void;
  encode: (
    instance: number,
    payload: string | Int8Array,
    protocolId: unknown,
    volume: number
  ) => Int8Array;
  decode: (instance: number, waveform: Int8Array) => Int8Array;
}>;

const OLENA_HEX = "14001861CA9AF8897928D300000202000203010C237585";
const OLENA_TEXT = "PGN1:2G01GREAKBW8JY98TC0000G20010608C4DTRA";

describe("Acoustic ggwave Text & Binary Round-Trip Gate", () => {
  it("round-trips Olena's 42-char PGN1 string over AUDIBLE_FASTEST (~2s) and AUDIBLE_FAST", async () => {
    const gg = await ggwaveFactory();
    const instance = gg.init(gg.getDefaultParameters());
    try {
      for (const proto of [
        gg.ProtocolId.GGWAVE_PROTOCOL_AUDIBLE_FASTEST,
        gg.ProtocolId.GGWAVE_PROTOCOL_AUDIBLE_FAST,
      ]) {
        const wave = gg.encode(instance, OLENA_TEXT, proto, 15);
        expect(wave.byteLength).toBeGreaterThan(0);
        const decodedRaw = gg.decode(instance, wave);
        const u8 = new Uint8Array(
          decodedRaw.buffer,
          decodedRaw.byteOffset,
          decodedRaw.byteLength
        );
        const decodedText = new TextDecoder().decode(u8);
        expect(decodedText).toBe(OLENA_TEXT);

        const packet = decodePacket(decodedText);
        expect(packet.hex).toBe(OLENA_HEX);
      }
    } finally {
      gg.free(instance);
    }
  });

  it("round-trips raw 23-byte binary payloads containing 0x00, 0x80, and 0xFF bit-for-bit", async () => {
    const gg = await ggwaveFactory();
    const instance = gg.init(gg.getDefaultParameters());
    try {
      // Payload 1: Olena's actual 23 bytes (contains 0x00 and high-bit bytes like 0xCA, 0xF8, 0xD3, 0x85)
      const olenaBytes = hexToBytes(OLENA_HEX);
      const olenaI8 = new Int8Array(
        olenaBytes.buffer,
        olenaBytes.byteOffset,
        olenaBytes.byteLength
      );
      const waveOlena = gg.encode(
        instance,
        olenaI8,
        gg.ProtocolId.GGWAVE_PROTOCOL_AUDIBLE_FAST,
        15
      );
      const decOlena = gg.decode(instance, waveOlena);
      const decOlenaU8 = new Uint8Array(
        decOlena.buffer,
        decOlena.byteOffset,
        decOlena.byteLength
      );
      expect(decOlenaU8.length).toBe(PACKET_BYTE_LENGTH);
      expect(bytesToHex(decOlenaU8)).toBe(OLENA_HEX);
      expect(encodePacketText(decOlenaU8)).toBe(OLENA_TEXT);

      // Payload 2: Stress binary vector explicitly exercising 0x00, 0x80, and 0xFF bytes + valid CRC-16
      const stress = new Uint8Array([
        0x10, 0x00, 0x80, 0xff, // version=1, 0x00, 0x80, 0xFF
        0xff, 0xff, 0xff, // lat unknown 0xFFFFFF
        0xff, 0xff, 0xff, // lon unknown 0xFFFFFF
        0x00, 0x80, 0x00, 0xff, 0x80, 0x00, 0xff, 0x80, 0x00, 0x00, 0x00,
        0x00, 0x00, // CRC placeholder
      ]);
      const crc = crc16CcittFalse(stress.subarray(0, 21));
      stress[21] = (crc >> 8) & 0xff;
      stress[22] = crc & 0xff;

      const stressI8 = new Int8Array(stress.buffer, stress.byteOffset, stress.byteLength);
      const waveStress = gg.encode(
        instance,
        stressI8,
        gg.ProtocolId.GGWAVE_PROTOCOL_AUDIBLE_FAST,
        15
      );
      const decStress = gg.decode(instance, waveStress);
      const decStressU8 = new Uint8Array(
        decStress.buffer,
        decStress.byteOffset,
        decStress.byteLength
      );
      expect(decStressU8.length).toBe(PACKET_BYTE_LENGTH);
      expect(Array.from(decStressU8)).toEqual(Array.from(stress));
      // Verify 0x00, 0x80, and 0xFF all survived intact
      expect(decStressU8.includes(0x00)).toBe(true);
      expect(decStressU8.includes(0x80)).toBe(true);
      expect(decStressU8.includes(0xff)).toBe(true);
    } finally {
      gg.free(instance);
    }
  });
});
