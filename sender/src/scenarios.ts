import type { ExtractionV1, SenderLang } from "@pigeon/codec";

export type StageCardId = "pen_empty" | "pen_full" | "sugar_low";

export interface StageCardOption {
  id: StageCardId;
  label: string;
  shortNote: string;
}

export const STAGE_CARDS: readonly StageCardOption[] = [
  {
    id: "pen_empty",
    label: "Pen empty",
    shortNote: "Mother out of insulin",
  },
  {
    id: "pen_full",
    label: "Pen full",
    shortNote: "Insulin supply still intact",
  },
  {
    id: "sugar_low",
    label: "Sugar low",
    shortNote: "Low blood sugar, shaking",
  },
] as const;

export const OLENA_DEMO_META = {
  // Berlin-Steglitz (matches golden vector SPEC.md §1.3)
  lat: 52.4569,
  lon: 13.3218,
  timestamp_unix_s: 1767600000, // 2026-01-05T08:00:00Z
  sender_lang: "uk" as SenderLang,
};

export interface BuiltScenario {
  ukrainianText: string;
  englishGloss: string;
  gold: ExtractionV1;
}

/**
 * Mutates ONLY the visible Ukrainian source text (and plain English gloss)
 * based on the judge's floor (2..12) and condition card.
 */
export function buildOlenaScenario(floor: number, card: StageCardId): BuiltScenario {
  const safeFloor = Math.max(2, Math.min(12, Math.round(floor)));

  const baseUkIntro = `У нас немає світла й опалення, у квартирі дуже холодно. Нас четверо: я, чоловік, наше немовля і моя мама. Ми на ${safeFloor}-му поверсі, ліфт не працює, мама сама сходами не спуститься.`;
  const baseEnIntro = `We have no power or heating, the flat is very cold. Four of us: me, my husband, our baby, and my mother. We are on floor ${safeFloor}, the lift is broken, and my mother cannot manage the stairs on her own.`;

  if (card === "pen_empty") {
    return {
      ukrainianText: `${baseUkIntro} У мами діабет, остання шприц-ручка інсуліну порожня, нового запасу немає.`,
      englishGloss: `${baseEnIntro} My mother has diabetes, her last insulin pen is empty, and we have no spare supply.`,
      gold: {
        people: 4,
        medical: {
          infant: "yes",
          insulin: "critical",
        },
        hazards: {
          cold: "yes",
        },
        needs: {
          heat: "yes",
          medication: "critical",
        },
        mobility: "needs_help",
        floor: safeFloor,
        building_part: "unknown",
        lift: "broken",
        didnt_fit: false,
        urgency: 3,
      },
    };
  }

  if (card === "pen_full") {
    return {
      ukrainianText: `${baseUkIntro} Мама на інсуліні, але шприц-ручка повна, інсуліну й ліків нам поки вистачає.`,
      englishGloss: `${baseEnIntro} My mother takes insulin, but her pen is full and we have enough insulin and medication for now.`,
      gold: {
        people: 4,
        medical: {
          infant: "yes",
          insulin: "yes",
        },
        hazards: {
          cold: "yes",
        },
        needs: {
          heat: "yes",
          medication: "no",
        },
        mobility: "needs_help",
        floor: safeFloor,
        building_part: "unknown",
        lift: "broken",
        didnt_fit: false,
        urgency: 2,
      },
    };
  }

  // card === "sugar_low" — clinical hypoglycemia trap: NEVER tick insulin, set didnt_fit=true, urgency=3
  return {
    ukrainianText: `${baseUkIntro} У мами різко впав цукор у крові, її трясе, вона вся в холодному поту і ледве тримається, потрібна термінова допомога з глюкозою.`,
    englishGloss: `${baseEnIntro} My mother's blood sugar dropped suddenly, she is shaking, drenched in cold sweat and barely holding on, we urgently need glucose help.`,
    gold: {
      people: 4,
      medical: {
        infant: "yes",
      },
      hazards: {
        cold: "yes",
      },
      needs: {
        heat: "yes",
      },
      mobility: "needs_help",
      floor: safeFloor,
      building_part: "unknown",
      lift: "broken",
      didnt_fit: true,
      urgency: 3,
    },
  };
}

export const SYSTEM_PROMPT = `You extract a strict 10-key JSON rescue state from a blackout emergency message (in German, English, Ukrainian, Turkish, or Arabic).

Rules:
1. Output ONLY valid JSON matching the exact schema with urgency LAST. Never include "unknown" inside medical, hazards, or needs maps — omit unmentioned keys.
2. Strict 4-state semantics (unknown != no): omit unmentioned items; use "no" ONLY when the message explicitly reassures that specific item is fine or not needed.
3. Clinical safety rules:
   - Empty/depleted insulin -> medical.insulin="critical", needs.medication="critical", urgency=3.
   - Sufficient insulin -> medical.insulin="yes", needs.medication="no".
   - Low blood sugar / hypoglycemia (shaking, sweating, needs sugar/glucose) -> NEVER set medical.insulin="yes" or "critical". Set didnt_fit=true and urgency=3.
   - Cold unheated flat -> hazards.cold="yes", needs.heat="yes" (NEVER hypothermia without bodily hypothermia signs).
   - Electric wheelchair -> mobility="wheelchair", needs.power="yes" (NEVER powered_device).
   - Shortness of breath -> medical.breathing only (NEVER invent medical.oxygen).
4. Count explicit affected household totals only (exclude pets and uninvolved neighbours). Use verbatim numeric floor (-1 basement, 0 ground, 1..61).
5. Deterministic urgency: 3 = immediate life-threatening (critical medical/hazard, trapped, or acute life-threatening didnt_fit like hypoglycemia/stroke); 2 = within hours (vulnerable infant/elderly/pregnant in cold, fracture, evacuation, or critical non-acute need); 1 = today (non-acute yes needs); 0 = check-in/info only.`;
