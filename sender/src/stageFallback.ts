import { parseAndValidateExtraction, type ExtractionV1 } from "@pigeon/codec";
import stageResultsRaw from "../../stage/stage_space_results.jsonl?raw";
import stageShaRaw from "../../stage/stage_space_results.sha256?raw";
import type { StageCardId } from "./scenarios.js";

interface RawStageResultRow {
  id: string;
  card: StageCardId;
  floor: number;
  base: {
    raw: string;
    latency_ms: number;
  };
}

export interface MeasuredBaseFallback {
  extraction: ExtractionV1;
  latencyMs: number;
  sha256Short: string;
}

export const STAGE_RESULTS_SHA256_SHORT = stageShaRaw.trim().slice(0, 8);

const MEASURED_BASE_BY_KEY = new Map<string, MeasuredBaseFallback>();

for (const line of stageResultsRaw.trim().split("\n")) {
  if (!line.trim()) continue;
  const row = JSON.parse(line) as RawStageResultRow;
  const extraction = parseAndValidateExtraction(row.base.raw);
  MEASURED_BASE_BY_KEY.set(`${row.card}_f${row.floor}`, {
    extraction,
    latencyMs: Math.round(row.base.latency_ms),
    sha256Short: STAGE_RESULTS_SHA256_SHORT,
  });
}

/**
 * Returns the verified real M2 Air Base measurement from stage/stage_space_results.jsonl
 * for the exact (card, floor) stage pick when live :8081 Base server is offline.
 */
export function getMeasuredBaseFallback(
  card: StageCardId,
  floor: number
): MeasuredBaseFallback | null {
  return MEASURED_BASE_BY_KEY.get(`${card}_f${Math.round(floor)}`) ?? null;
}
