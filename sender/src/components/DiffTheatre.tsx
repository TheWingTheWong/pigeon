import { useState } from "react";
import type { ExtractionV1 } from "@pigeon/codec";
import { computeReadBackDiff } from "@pigeon/render";
import { streamExtractionFromLlama } from "../llamaClient.js";

export interface DiffTheatreProps {
  sourceMessage: string;
  englishGloss: string;
  gold: ExtractionV1;
  tunedUrl: string;
  baseUrl: string;
  initialPigeonExtraction: ExtractionV1 | null;
  onClose: () => void;
}

export function DiffTheatre({
  sourceMessage,
  englishGloss,
  gold,
  tunedUrl,
  baseUrl,
  initialPigeonExtraction,
  onClose,
}: DiffTheatreProps) {
  const [running, setRunning] = useState(false);
  const [baseResult, setBaseResult] = useState<ExtractionV1 | null>(null);
  const [pigeonResult, setPigeonResult] = useState<ExtractionV1 | null>(
    initialPigeonExtraction
  );
  const [baseMs, setBaseMs] = useState<number | null>(null);
  const [pigeonMs, setPigeonMs] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function runComparison() {
    setRunning(true);
    setError(null);
    try {
      const [baseRes, pigeonRes] = await Promise.all([
        streamExtractionFromLlama({ baseUrl, message: sourceMessage }),
        streamExtractionFromLlama({ baseUrl: tunedUrl, message: sourceMessage }),
      ]);
      setBaseResult(baseRes.extraction);
      setBaseMs(baseRes.elapsedMs);
      setPigeonResult(pigeonRes.extraction);
      setPigeonMs(pigeonRes.elapsedMs);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not reach both local servers (:8080 and :8081)"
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
                <div className="picker-kicker">UNTRAINED MODEL (:8081)</div>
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
                <div className="picker-kicker">PIGEON FINE-TUNED (:8080)</div>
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
        </>
      ) : (
        <div style={{ color: "#9aa4b2", fontSize: 16, padding: "18px 0" }}>
          Click <strong>Run Live Side-by-Side</strong> to run the exact same message through
          the untrained base model on <code>{baseUrl}</code> and the Pigeon fine-tuned model
          on <code>{tunedUrl}</code>.
        </div>
      )}
    </section>
  );
}
