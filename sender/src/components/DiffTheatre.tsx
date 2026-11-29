import { useEffect, useState } from "react";
import type { ExtractionV1 } from "@pigeon/codec";
import { computeReadBackDiff } from "@pigeon/render";
import { streamExtractionFromLlama } from "../llamaClient.js";
import type { StageCardId } from "../scenarios.js";
import {
  STAGE_RESULTS_SHA256_SHORT,
  getMeasuredBaseFallback,
} from "../stageFallback.js";

export interface DiffTheatreProps {
  sourceMessage: string;
  englishGloss: string;
  gold: ExtractionV1;
  tunedUrl: string;
  baseUrl: string;
  stageCard?: StageCardId;
  stageFloor?: number;
  initialPigeonExtraction: ExtractionV1 | null;
  onClose: () => void;
}

type BaseSourceMode = "live" | "m2_verified";

export function DiffTheatre({
  sourceMessage,
  englishGloss,
  gold,
  tunedUrl,
  baseUrl,
  stageCard,
  stageFloor,
  initialPigeonExtraction,
  onClose,
}: DiffTheatreProps) {
  const [running, setRunning] = useState(false);
  const [baseResult, setBaseResult] = useState<ExtractionV1 | null>(null);
  const [baseSource, setBaseSource] = useState<BaseSourceMode | null>(null);
  const [pigeonResult, setPigeonResult] = useState<ExtractionV1 | null>(
    initialPigeonExtraction
  );
  const [baseMs, setBaseMs] = useState<number | null>(null);
  const [pigeonMs, setPigeonMs] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Reset comparison if stage pick changes while Diff Theatre is open
  useEffect(() => {
    setBaseResult(null);
    setBaseSource(null);
    setBaseMs(null);
    setPigeonResult(initialPigeonExtraction);
    setPigeonMs(null);
    setError(null);
  }, [sourceMessage, initialPigeonExtraction]);

  async function runComparison() {
    setRunning(true);
    setError(null);
    try {
      const [baseOutcome, pigeonOutcome] = await Promise.allSettled([
        streamExtractionFromLlama({ baseUrl, message: sourceMessage }),
        streamExtractionFromLlama({ baseUrl: tunedUrl, message: sourceMessage }),
      ]);

      // Tuned (:8080) must succeed live (or reuse already-captured live extraction)
      if (pigeonOutcome.status === "fulfilled") {
        setPigeonResult(pigeonOutcome.value.extraction);
        setPigeonMs(pigeonOutcome.value.elapsedMs);
      } else if (!pigeonResult) {
        throw new Error(
          `Pigeon server (${tunedUrl}) unreachable: ${
            pigeonOutcome.reason instanceof Error
              ? pigeonOutcome.reason.message
              : String(pigeonOutcome.reason)
          }`
        );
      }

      // Base (:8081) live primary path; automatic honest fallback to M2 Air measured record if :8081 is offline
      if (baseOutcome.status === "fulfilled") {
        setBaseResult(baseOutcome.value.extraction);
        setBaseMs(baseOutcome.value.elapsedMs);
        setBaseSource("live");
      } else if (stageCard !== undefined && stageFloor !== undefined) {
        const measured = getMeasuredBaseFallback(stageCard, stageFloor);
        if (measured) {
          setBaseResult(measured.extraction);
          setBaseMs(measured.latencyMs);
          setBaseSource("m2_verified");
        } else {
          throw new Error(
            `Base server (${baseUrl}) unreachable and no measured stage record found`
          );
        }
      } else {
        throw new Error(
          `Base server (${baseUrl}) unreachable: ${
            baseOutcome.reason instanceof Error
              ? baseOutcome.reason.message
              : String(baseOutcome.reason)
          }`
        );
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not reach local model servers (:8080 and :8081)"
      );
    } finally {
      setRunning(false);
    }
  }

  const diff =
    baseResult && pigeonResult
      ? computeReadBackDiff(gold, baseResult, pigeonResult)
      : null;

  return (
    <section className="panel" aria-label="Diff Theatre — Fine-tune ON vs OFF">
      <div className="diff-header">
        <div>
          <div className="picker-kicker">
            DIFF THEATRE · IDENTICAL MESSAGE · IDENTICAL PROMPT · IDENTICAL SCHEMA · TEMP 0
          </div>
          <h2 style={{ margin: "6px 0 0", fontSize: 32, fontWeight: 800 }}>
            Untrained base vs. Pigeon fine-tuned
          </h2>
        </div>

        <div style={{ display: "flex", gap: 10 }}>
          <button
            type="button"
            className="btn btn-primary"
            disabled={running}
            onClick={() => void runComparison()}
          >
            {running ? "Running :8081 vs :8080..." : "Run Live Side-by-Side"}
          </button>
          <button type="button" className="btn" onClick={onClose}>
            Fine-tune: ON
          </button>
        </div>
      </div>

      <div className="source-message-box">
        <div style={{ fontSize: 15, color: "#9aa4b2" }}>
          <strong style={{ color: "#f3f4f6" }}>What she wrote:</strong> {englishGloss}
        </div>
      </div>

      {error && <div className="status-pill warn">{error}</div>}

      {diff ? (
        <>
          <div className="diff-score-bar">
            <div className={`score-card ${diff.baseFixes > 0 ? "bad" : "good"}`}>
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                  <span className="picker-kicker">
                    {baseSource === "m2_verified"
                      ? "UNTRAINED MODEL (SINGLE-SERVER FALLBACK)"
                      : "UNTRAINED MODEL (LIVE :8081)"}
                  </span>
                  {baseSource === "m2_verified" && (
                    <span className="status-pill warn">
                      Measured on this M2 Air · SHA-256 {STAGE_RESULTS_SHA256_SHORT}
                    </span>
                  )}
                </div>
                <div style={{ fontSize: 16, fontWeight: 700, marginTop: 4 }}>
                  Boxes she must fix
                </div>
                <div style={{ fontSize: 12, fontFamily: "var(--font-mono)", color: "#fecaca", marginTop: 4 }}>
                  {diff.baseWrongTreatment} wrong treatment · {diff.baseInvented} not said ·{" "}
                  {diff.baseDowngraded} downgraded{baseMs !== null ? ` · ${baseMs} ms` : ""}
                </div>
              </div>
              <div className="score-num">{diff.baseFixes}</div>
            </div>

            <div className={`score-card ${diff.pigeonFixes === 0 ? "good" : "bad"}`}>
              <div>
                <div className="picker-kicker">PIGEON FINE-TUNED (LIVE :8080)</div>
                <div style={{ fontSize: 16, fontWeight: 700, marginTop: 4 }}>
                  Boxes she must fix
                </div>
                <div style={{ fontSize: 12, fontFamily: "var(--font-mono)", color: "#a7f3d0", marginTop: 4 }}>
                  {diff.pigeonWrongTreatment} wrong treatment · {diff.pigeonInvented} not said ·{" "}
                  {diff.pigeonDowngraded} downgraded{pigeonMs !== null ? ` · ${pigeonMs} ms` : ""}
                </div>
              </div>
              <div className="score-num">{diff.pigeonFixes}</div>
            </div>
          </div>

          <div style={{ overflowX: "auto" }}>
          <table className="diff-table">
            <thead>
              <tr>
                <th style={{ width: "26%" }}>What she wrote</th>
                <th style={{ width: "37%" }}>Untrained model (rescuers see)</th>
                <th style={{ width: "37%" }}>Pigeon fine-tuned (rescuers see)</th>
              </tr>
            </thead>
            <tbody>
              {diff.rows.map((row) => (
                <tr key={row.field}>
                  <td>
                    <div style={{ fontSize: 12, fontFamily: "var(--font-mono)", color: "#9aa4b2" }}>
                      {row.label}
                    </div>
                    <div style={{ fontWeight: 600, marginTop: 2 }}>{row.goldText}</div>
                  </td>
                  <td className={row.baseTag !== "match" ? "diff-cell-bad" : undefined}>
                    <span>{row.baseText}</span>
                    {row.baseTag !== "match" && (
                      <span className="diff-tag">{row.baseTag}</span>
                    )}
                  </td>
                  <td className={row.pigeonTag !== "match" ? "diff-cell-bad" : undefined}>
                    <span>{row.pigeonText}</span>
                    {row.pigeonTag !== "match" && (
                      <span className="diff-tag">{row.pigeonTag}</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        </>
      ) : (
        <div style={{ color: "#9aa4b2", fontSize: 16, padding: "18px 0" }}>
          Click <strong>Run Live Side-by-Side</strong> to run the exact same message through
          the untrained base model on <code>{baseUrl}</code> and the Pigeon fine-tuned model
          on <code>{tunedUrl}</code>. If <code>{baseUrl}</code> is stopped in single-server mode,
          the verified M2 Air Base record (SHA-256 <code>{STAGE_RESULTS_SHA256_SHORT}</code>) is
          loaded automatically with a visible source badge.
        </div>
      )}
    </section>
  );
}
