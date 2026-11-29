import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import {
  EPOCH_UNIX_S,
  PACKET_BYTE_LENGTH,
  PacketError,
  decodePacket,
  encodePacket,
  extractionToPacket,
  nextCrockfordSymbol,
  type ExtractionV1,
} from "@pigeon/codec";
import {
  RENDER_LANGS,
  TEMPLATES,
  renderConfirmationCard,
  renderRescueCard,
} from "../src/index.js";

interface StageSpaceRow {
  id: string;
  card: "pen_empty" | "pen_full" | "sugar_low";
  floor: number;
  lang: "uk";
  message: string;
  en_gloss: string;
  label: ExtractionV1;
}

const STAGE_SPACE_PATH = resolve(__dirname, "../../stage/space.jsonl");
const STAGE_ROWS: StageSpaceRow[] = readFileSync(STAGE_SPACE_PATH, "utf8")
  .trim()
  .split("\n")
  .map((line) => JSON.parse(line) as StageSpaceRow);

const OLENA_HEX = "14001861CA9AF8897928D300000202000203010C237585";
const OLENA_TEXT = "PGN1:2G01GREAKBW8JY98TC0000G20010608C4DTRA";

const DEMO_META = {
  timestamp_unix_s: EPOCH_UNIX_S + (6241 - 1) * 60, // 2026-01-05T08:00:00Z
  lat: 52.4569,
  lon: 13.3218,
  sender_confirmed: true,
  sender_lang: "uk" as const,
};

const INSULIN_WORDS = [/insulin/i, /інсулін/i, /insülin/i, /أنسولين/];
const UNSAFE_ADMIN_PATTERNS = [/verabreichen/i, /spritzen/i, /give insulin/i, /inject/i, /administer/i];

describe("Exhaustive 33-Combo Stage Audit (11 floors [2..12] x 3 cards)", () => {
  it("loads all 33 stage combinations (floors 2..12 x pen_empty, pen_full, sugar_low)", () => {
    expect(STAGE_ROWS.length).toBe(33);
    const combos = new Set(STAGE_ROWS.map((r) => `${r.card}_f${r.floor}`));
    for (const card of ["pen_empty", "pen_full", "sugar_low"] as const) {
      for (let floor = 2; floor <= 12; floor++) {
        expect(combos.has(`${card}_f${floor}`)).toBe(true);
      }
    }
  });

  it("packs, unpacks bit-for-bit, verifies CRC-16, and rejects ALL 37x33=1,221 single-char tampers", () => {
    for (const row of STAGE_ROWS) {
      const packet = extractionToPacket(row.label, DEMO_META);
      const encoded = encodePacket(packet);

      expect(encoded.bytes.length).toBe(PACKET_BYTE_LENGTH);
      expect(encoded.text.length).toBe(42);
      expect(encoded.text.startsWith("PGN1:")).toBe(true);

      if (row.card === "pen_empty" && row.floor === 4) {
        expect(encoded.hex).toBe(OLENA_HEX);
        expect(encoded.text).toBe(OLENA_TEXT);
      }

      const decoded = decodePacket(encoded.text);
      expect(decoded.hex).toBe(encoded.hex);
      expect(decoded.packet.floor).toBe(row.floor);
      expect(decoded.packet.people).toBe(row.label.people);
      expect(decoded.packet.urgency).toBe(row.label.urgency);
      expect(decoded.packet.medical).toEqual(row.label.medical);
      expect(decoded.packet.hazards).toEqual(row.label.hazards);
      expect(decoded.packet.needs).toEqual(row.label.needs);
      expect(decoded.packet.mobility).toBe(row.label.mobility);
      expect(decoded.packet.lift).toBe(row.label.lift);
      expect(decoded.packet.flags.didnt_fit).toBe(row.label.didnt_fit);
      expect(decoded.packet.sender_lang).toBe("uk");

      // Reject EVERY single-char deterministic Crockford step across positions 0..36
      const body = encoded.text.slice(5);
      for (let i = 0; i < 37; i++) {
        const nextCh = nextCrockfordSymbol(body[i]!);
        const tampered = "PGN1:" + body.slice(0, i) + nextCh + body.slice(i + 1);
        expect(() => decodePacket(tampered)).toThrow(PacketError);
      }
    }
  });

  it("renders all 33 combos cleanly in all 5 languages (RTL Arabic, Ukrainian floor note, clinical safety, zero exclamation marks)", () => {
    for (const row of STAGE_ROWS) {
      const packet = decodePacket(encodePacket(extractionToPacket(row.label, DEMO_META)).text).packet;

      for (const lang of RENDER_LANGS) {
        const card = renderRescueCard(packet, lang);
        const conf = renderConfirmationCard(packet, lang);

        // Directionality
        expect(card.dir).toBe(lang === "ar" ? "rtl" : "ltr");
        expect(conf.dir).toBe(lang === "ar" ? "rtl" : "ltr");

        // Ukrainian floor note MUST appear on every floor 2..12
        expect(card.location.floor).toBe(TEMPLATES[lang].ui.floorNumber(row.floor));
        expect(card.location.ukrainianFloorNote).toBe(TEMPLATES[lang].ui.ukrainianFloorNote);
        if (lang === "de") {
          expect(card.location.ukrainianFloorNote).toBe("(ukr. Zählung: EG = 1)");
        }

        // Zero exclamation marks in any rendered copy
        for (const line of card.summaryLines) {
          expect(line.includes("!")).toBe(false);
        }
        for (const chip of conf.chips) {
          expect(chip.valueText.includes("!")).toBe(false);
        }

        // Card-specific clinical safety invariants
        if (row.card === "pen_empty") {
          expect(card.urgency).toBe(3);
          const ins = card.medicalActive.find((i) => i.key === "insulin");
          expect(ins?.level).toBe("critical");
          if (lang === "de") {
            expect(ins?.text).toBe("Insulinvorrat laut Meldung aufgebraucht");
          }
          for (const pat of UNSAFE_ADMIN_PATTERNS) {
            expect(pat.test(ins!.text)).toBe(false);
          }
          const medNeed = card.needsActive.find((i) => i.key === "medication");
          expect(medNeed?.level).toBe("critical");
        } else if (row.card === "pen_full") {
          expect(card.urgency).toBe(2);
          const ins = card.medicalActive.find((i) => i.key === "insulin");
          expect(ins?.level).toBe("yes");
          expect(card.needsActive.find((i) => i.key === "medication")).toBeUndefined();
          expect(card.explicitNo.find((i) => i.key === "medication")?.level).toBe("no");
        } else {
          // sugar_low: NEVER mentions insulin in medical, needs, explicitNo, or summaryLines
          expect(card.urgency).toBe(3);
          expect(card.didntFit).toBe(true);
          expect(card.didntFitAlert).toBeTruthy();
          expect(card.medicalActive.find((i) => i.key === "insulin")).toBeUndefined();
          expect(card.needsActive.find((i) => i.key === "medication")).toBeUndefined();
          expect(card.explicitNo.find((i) => i.key === "insulin")).toBeUndefined();
          const allRenderedText = card.summaryLines.join(" ");
          for (const re of INSULIN_WORDS) {
            expect(re.test(allRenderedText)).toBe(false);
          }
        }
      }
    }
  });
});
