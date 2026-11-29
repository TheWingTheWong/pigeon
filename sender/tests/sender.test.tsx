import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { parseAndValidateExtraction, type ExtractionV1 } from "@pigeon/codec";
import { SYSTEM_PROMPT, buildOlenaScenario, type StageCardId } from "../src/scenarios.js";
import {
  STAGE_RESULTS_SHA256_SHORT,
  getMeasuredBaseFallback,
} from "../src/stageFallback.js";
import {
  diffChangedFields,
  emptyPartialExtraction,
  parsePartialExtraction,
} from "../src/partialJson.js";
import { StageSlides, type ScoreboardMetrics } from "../src/components/StageSlides.js";
import scoreboardJson from "../src/scoreboard.json";

const CARDS: StageCardId[] = ["pen_empty", "pen_full", "sugar_low"];

interface StageSpaceRow {
  card: StageCardId;
  floor: number;
  message: string;
  en_gloss: string;
  label: ExtractionV1;
}

interface StageResultRow {
  card: StageCardId;
  floor: number;
  base: { raw: string; latency_ms: number };
}

describe("Sender Stage Scenarios & Prompt Contract", () => {
  it("matches all 33 (card, floor) entries in stage/space.jsonl 1:1", () => {
    const raw = readFileSync(resolve(__dirname, "../../stage/space.jsonl"), "utf8");
    const rows = raw
      .trim()
      .split("\n")
      .map((line) => JSON.parse(line) as StageSpaceRow);
    expect(rows.length).toBe(33);

    for (const row of rows) {
      const built = buildOlenaScenario(row.floor, row.card);
      expect(built.ukrainianText).toBe(row.message);
      expect(built.englishGloss).toBe(row.en_gloss);
      expect(built.gold).toEqual(row.label);
    }
  });

  it("uses the exact frozen DS2 task_description from distil/ds1/job_description.json", () => {
    const jd = JSON.parse(
      readFileSync(resolve(__dirname, "../../distil/ds1/job_description.json"), "utf8")
    ) as { task_description: string };
    expect(SYSTEM_PROMPT).toBe(jd.task_description);
  });
});

describe("Diff Theatre M2 Air Fallback Contract (stage/stage_space_results.jsonl)", () => {
  it("resolves all 33 combos with verified SHA-256 78306d4e and valid ExtractionV1 payloads", () => {
    const shaFile = readFileSync(
      resolve(__dirname, "../../stage/stage_space_results.sha256"),
      "utf8"
    ).trim();
    expect(shaFile.startsWith("78306d4e")).toBe(true);
    expect(STAGE_RESULTS_SHA256_SHORT).toBe("78306d4e");

    const raw = readFileSync(
      resolve(__dirname, "../../stage/stage_space_results.jsonl"),
      "utf8"
    );
    const rows = raw
      .trim()
      .split("\n")
      .map((line) => JSON.parse(line) as StageResultRow);
    expect(rows.length).toBe(33);

    for (const card of CARDS) {
      for (let floor = 2; floor <= 12; floor++) {
        const fb = getMeasuredBaseFallback(card, floor);
        expect(fb).not.toBeNull();
        expect(fb!.sha256Short).toBe("78306d4e");
        expect(fb!.latencyMs).toBeGreaterThan(0);

        const sourceRow = rows.find((r) => r.card === card && r.floor === floor)!;
        expect(fb!.extraction).toEqual(parseAndValidateExtraction(sourceRow.base.raw));
      }
    }
  });
});

describe("Incremental Streaming Partial-JSON Parser", () => {
  it("detects fields as tokens arrive and lights urgency LAST", () => {
    const chunks = [
      '{"people": 4, ',
      '"medical": {"infant": "yes", ',
      '"insulin": "critical"}, ',
      '"hazards": {"cold": "yes"}, ',
      '"needs": {"heat": "yes", "medication": "critical"}, ',
      '"mobility": "needs_help", "floor": 4, "building_part": "unknown", "lift": "broken", "didnt_fit": false, ',
      '"urgency": 3}',
    ];

    let buf = "";
    let prev = emptyPartialExtraction();
    const order: string[] = [];
    for (const chunk of chunks) {
      buf += chunk;
      const next = parsePartialExtraction(buf);
      const changed = diffChangedFields(prev, next);
      order.push(...changed);
      prev = next;
    }

    expect(order).toContain("people");
    expect(order).toContain("medical.insulin");
    expect(order).toContain("needs.medication");
    expect(order[order.length - 1]).toBe("urgency");
  });
});

describe("StageSlides & Scoreboard JSON Contract (eval/run_final_sweep.py)", () => {
  it("matches the sealed Suite D sweep numbers written to eval/scoreboard_final.json", () => {
    expect(scoreboardJson).toEqual({
      datasetLabel: "Sealed Suite D (Clinical Safety, N=40)",
      sampleCount: 40,
      baseFixes: 11.05,
      pigeonFixes: 0.28,
      teacherFixes: 0.12,
    });
  });

  it("renders all 4 slides cleanly with pre-sweep null metrics and populated Sunday sweep payload, with zero exclamation marks", () => {
    const nullMetrics: ScoreboardMetrics = {
      datasetLabel: null,
      sampleCount: null,
      baseFixes: null,
      pigeonFixes: null,
      teacherFixes: null,
    };

    // S1: When power and signal die.
    const htmlS1 = renderToStaticMarkup(
      <StageSlides initialSlide={1} metrics={scoreboardJson as ScoreboardMetrics} onExit={() => {}} />
    );
    expect(htmlS1).toContain("When power and signal die.");
    expect(htmlS1).toContain("Insulinvorrat laut Meldung aufgebraucht");
    expect(htmlS1).toContain("(ukr. Zählung: EG = 1)");
    expect(htmlS1).not.toContain("!");

    // S2 (pre-sweep honest null state)
    const htmlS2Null = renderToStaticMarkup(
      <StageSlides initialSlide={2} metrics={nullMetrics} onExit={() => {}} />
    );
    expect(htmlS2Null).toContain("Boxes she must fix.");
    expect(htmlS2Null).toContain("Awaiting final measurement");
    expect(htmlS2Null).not.toContain("!");

    // S2 (real sealed Suite D payload matching eval/run_final_sweep.py build_ui_scoreboard_payload())
    const populated: ScoreboardMetrics = scoreboardJson as ScoreboardMetrics;
    const htmlS2Pop = renderToStaticMarkup(
      <StageSlides initialSlide={2} metrics={populated} onExit={() => {}} />
    );
    expect(htmlS2Pop).toContain("Boxes she must fix.");
    expect(htmlS2Pop).toContain("11.05");
    expect(htmlS2Pop).toContain("0.28");
    expect(htmlS2Pop).toContain("Cloud teacher 0.12");
    expect(htmlS2Pop).not.toContain("Awaiting final measurement");
    expect(htmlS2Pop).not.toContain("!");

    // S3: How it reaches a rescuer.
    const htmlS3 = renderToStaticMarkup(
      <StageSlides initialSlide={3} onExit={() => {}} />
    );
    expect(htmlS3).toContain("How it reaches a rescuer.");
    expect(htmlS3).toContain("ClickHouse");
    expect(htmlS3).toContain("Verify");
    expect(htmlS3).toContain("Gemini");
    expect(htmlS3).toContain("Aikido");
    expect(htmlS3).not.toContain("!");

    // S4: Zero-word 23-Square Band alone on charcoal
    const htmlS4 = renderToStaticMarkup(
      <StageSlides initialSlide={4} onExit={() => {}} />
    );
    expect(htmlS4).toContain("s4-grid");
    expect(htmlS4).not.toContain("When power and signal die.");
    expect(htmlS4).not.toContain("!");
  });
});
