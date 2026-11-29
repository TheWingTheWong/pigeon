import type { ExtractionV1, SenderLang } from "@pigeon/codec";
import jobDescription from "../../distil/ds1/job_description.json";
import stageSpaceRaw from "../../stage/space.jsonl?raw";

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

interface StageSpaceRow {
  card: StageCardId;
  floor: number;
  message: string;
  en_gloss: string;
  label: ExtractionV1;
}

const STAGE_SPACE_BY_KEY = new Map<string, BuiltScenario>();
for (const line of stageSpaceRaw.trim().split("\n")) {
  if (!line.trim()) continue;
  const row = JSON.parse(line) as StageSpaceRow;
  STAGE_SPACE_BY_KEY.set(`${row.card}_f${row.floor}`, {
    ukrainianText: row.message,
    englishGloss: row.en_gloss,
    gold: row.label,
  });
}

/**
 * Looks up the exact frozen stage source text, English gloss, and gold label
 * from stage/space.jsonl for the judge's floor (2..12) and condition card.
 */
export function buildOlenaScenario(floor: number, card: StageCardId): BuiltScenario {
  const safeFloor = Math.max(2, Math.min(12, Math.round(floor)));
  const entry = STAGE_SPACE_BY_KEY.get(`${card}_f${safeFloor}`);
  if (!entry) {
    throw new Error(`Missing stage/space.jsonl entry for ${card} floor ${safeFloor}`);
  }
  return entry;
}

export const SYSTEM_PROMPT: string = jobDescription.task_description;
