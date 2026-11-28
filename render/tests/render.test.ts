import { describe, expect, it } from "vitest";
import { decodePacket, type PacketV1 } from "@pigeon/codec";
import {
  RENDER_LANGS,
  TEMPLATES,
  boxesToFix,
  computeReadBackDiff,
  detectBrowserLang,
  renderConfirmationCard,
  renderRescueCard,
} from "../src/index.js";

const OLENA_TEXT = "PGN1:2G01GREAKBW8JY98TC0000G20010608C4DTRA";
const OLENA = decodePacket(OLENA_TEXT).packet;

describe("5-Language Zero-AI Renderer", () => {
  it("renders Olena in all 5 languages with correct RTL flag for Arabic", () => {
    for (const lang of RENDER_LANGS) {
      const card = renderRescueCard(OLENA, lang);
      expect(card.lang).toBe(lang);
      expect(card.dir).toBe(lang === "ar" ? "rtl" : "ltr");
      expect(card.urgency).toBe(3);
      expect(card.confirmed).toBe(true);
      expect(card.medicalActive.length).toBe(2);
      expect(card.hazardsActive.length).toBe(1);
      expect(card.needsActive.length).toBe(2);
      expect(card.location.ukrainianFloorNote).toBe(TEMPLATES[lang].ui.ukrainianFloorNote);
    }
  });

  it("uses exact safe German clinical phrasing and Ukrainian floor note", () => {
    const de = renderRescueCard(OLENA, "de");
    const insulinItem = de.medicalActive.find((i) => i.key === "insulin");
    expect(insulinItem?.text).toBe("Insulinvorrat laut Meldung aufgebraucht");
    expect(de.location.floor).toBe("4. Stock");
    expect(de.location.ukrainianFloorNote).toBe("(ukr. Zählung: EG = 1)");
    expect(TEMPLATES.de.crcErrorTitle).toBe("Prüfsumme falsch. Nicht verwenden.");
  });

  it("omits Ukrainian floor note when sender_lang !== 'uk' or floor < 1", () => {
    const deSender: PacketV1 = { ...OLENA, sender_lang: "de", floor: 4 };
    expect(renderRescueCard(deSender, "de").location.ukrainianFloorNote).toBeNull();

    const groundUk: PacketV1 = { ...OLENA, sender_lang: "uk", floor: 0 };
    expect(renderRescueCard(groundUk, "de").location.ukrainianFloorNote).toBeNull();

    const basementUk: PacketV1 = { ...OLENA, sender_lang: "uk", floor: -1 };
    expect(renderRescueCard(basementUk, "de").location.ukrainianFloorNote).toBeNull();
  });

  it("detects browser language accurately with 'en' fallback", () => {
    expect(detectBrowserLang("de-DE")).toBe("de");
    expect(detectBrowserLang("uk-UA")).toBe("uk");
    expect(detectBrowserLang("tr")).toBe("tr");
    expect(detectBrowserLang("ar-EG")).toBe("ar");
    expect(detectBrowserLang("fr-FR")).toBe("en");
    expect(detectBrowserLang(undefined)).toBe("en");
  });

  it("maps every Confirmation Card chip back to its editable field", () => {
    const conf = renderConfirmationCard(OLENA, "uk");
    expect(conf.lang).toBe("uk");
    expect(conf.confirmed).toBe(true);
    const fields = conf.chips.map((c) => c.field);
    expect(fields).toContain("urgency");
    expect(fields).toContain("medical.insulin");
    expect(fields).toContain("medical.infant");
    expect(fields).toContain("hazards.cold");
    expect(fields).toContain("needs.heat");
    expect(fields).toContain("needs.medication");
    expect(fields).toContain("people");
    expect(fields).toContain("floor");
    expect(fields).toContain("lift");
    expect(fields).toContain("mobility");
    for (const chip of conf.chips) {
      expect(chip.byteIndices.length).toBeGreaterThanOrEqual(1);
    }
  });
});

describe("Read-Back Diff & boxesToFix (39-field Hamming distance)", () => {
  it("computes exact 39-field Hamming distance and tags wrong treatment / not said / downgraded", () => {
    // Gold: Card C (Sugar low — hypoglycemia trap: NO insulin, didnt_fit=true, urgency=3)
    const gold: PacketV1 = {
      ...OLENA,
      flags: { ...OLENA.flags, didnt_fit: true },
      urgency: 3,
      medical: { infant: "yes" },
      hazards: { cold: "yes" },
      needs: { heat: "yes" },
    };

    // Untrained Base: ticks insulin=critical (wrong treatment!), invents hypothermia=yes (not said!), drops didnt_fit (downgraded!)
    const base: PacketV1 = {
      ...gold,
      flags: { ...gold.flags, didnt_fit: false },
      medical: { infant: "yes", insulin: "critical", hypothermia: "yes" },
    };

    // Pigeon fine-tuned: matches gold 100%
    const pigeon: PacketV1 = { ...gold };

    expect(boxesToFix(gold, pigeon)).toBe(0);
    expect(boxesToFix(gold, base)).toBe(3);
    expect(boxesToFix(gold, null)).toBe(39);

    const diff = computeReadBackDiff(gold, base, pigeon);
    expect(diff.baseFixes).toBe(3);
    expect(diff.pigeonFixes).toBe(0);
    expect(diff.baseWrongTreatment).toBe(1);
    expect(diff.baseInvented).toBe(1);
    expect(diff.baseDowngraded).toBe(1);

    const insulinRow = diff.rows.find((r) => r.field === "medical.insulin");
    expect(insulinRow?.baseTag).toBe("wrong treatment");
    expect(insulinRow?.pigeonTag).toBe("match");

    const hypoRow = diff.rows.find((r) => r.field === "medical.hypothermia");
    expect(hypoRow?.baseTag).toBe("not said");

    const fitRow = diff.rows.find((r) => r.field === "didnt_fit");
    expect(fitRow?.baseTag).toBe("downgraded");
  });
});
