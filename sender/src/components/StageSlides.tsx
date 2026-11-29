import { useCallback, useEffect, useMemo, useState } from "react";
import { decodePacket, type PacketV1 } from "@pigeon/codec";
import { renderRescueCard } from "@pigeon/render";
import { playPacketChirp } from "../acoustic.js";
import scoreboardData from "../scoreboard.json";
import { buildOlenaScenario } from "../scenarios.js";

const OLENA_GOLDEN_TEXT = "PGN1:2G01GREAKBW8JY98TC0000G20010608C4DTRA";

export interface ScoreboardMetrics {
  datasetLabel: string | null;
  sampleCount: number | null;
  baseFixes: number | null;
  pigeonFixes: number | null;
  teacherFixes: number | null;
}

export interface StageSlidesProps {
  activePacket?: PacketV1;
  activePacketBytes?: Uint8Array;
  activePacketText?: string;
  metrics?: ScoreboardMetrics;
  initialSlide?: 1 | 2 | 3 | 4;
  onExit: () => void;
}

export function StageSlides({
  activePacket,
  activePacketBytes,
  activePacketText,
  metrics = scoreboardData as ScoreboardMetrics,
  initialSlide = 1,
  onExit,
}: StageSlidesProps) {
  const [slide, setSlide] = useState<1 | 2 | 3 | 4>(initialSlide);
  const [chirping, setChirping] = useState(false);

  const golden = useMemo(() => decodePacket(OLENA_GOLDEN_TEXT), []);
  const olenaText = useMemo(() => buildOlenaScenario(4, "pen_empty").ukrainianText, []);
  const germanCard = useMemo(() => renderRescueCard(golden.packet, "de"), [golden.packet]);

  const s4Packet = activePacket ?? golden.packet;
  const s4Bytes = activePacketBytes ?? golden.bytes;
  const s4Text = activePacketText ?? OLENA_GOLDEN_TEXT;

  const triggerChirp = useCallback(async () => {
    if (chirping) return;
    setChirping(true);
    try {
      await playPacketChirp(s4Text);
    } finally {
      setChirping(false);
    }
  }, [chirping, s4Text]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) {
        return;
      }
      if (e.key === "Escape") {
        onExit();
      } else if (e.key === "1") {
        setSlide(1);
      } else if (e.key === "2") {
        setSlide(2);
      } else if (e.key === "3") {
        setSlide(3);
      } else if (e.key === "4") {
        setSlide(4);
      } else if (e.key === "ArrowRight") {
        setSlide((s) => (s < 4 ? ((s + 1) as 1 | 2 | 3 | 4) : s));
      } else if (e.key === "ArrowLeft") {
        setSlide((s) => (s > 1 ? ((s - 1) as 1 | 2 | 3 | 4) : s));
      } else if (e.key === " " && slide === 4) {
        e.preventDefault();
        void triggerChirp();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onExit, slide, triggerChirp]);

  const hasMeasuredScores =
    typeof metrics.baseFixes === "number" && typeof metrics.pigeonFixes === "number";

  const maxBar = hasMeasuredScores
    ? Math.max(metrics.baseFixes!, metrics.pigeonFixes!, metrics.teacherFixes ?? 0, 1) * 1.15
    : 10;

  return (
    <div className="slides-viewport" role="region" aria-label={`Stage slide S${slide}`}>
      {/* Slide S1: When power and signal die. */}
      {slide === 1 && (
        <section className="slide-frame">
          <h1 className="slide-headline">When power and signal die.</h1>

          <div className="s1-flow">
            <div className="s1-card s1-source">
              <div className="s1-blur-text">{olenaText}</div>
            </div>

            <div className="slide-arrow" aria-hidden="true">→</div>

            <div className="s1-band-col">
              <div className="s1-mini-band">
                {Array.from(golden.bytes).map((b, i) => {
                  const zone =
                    i <= 9
                      ? "zone-header"
                      : i >= 21
                        ? "zone-crc-ok"
                        : b === 0
                          ? "zone-payload-empty"
                          : i === 10 || i === 11
                            ? "zone-payload-crimson"
                            : "zone-payload-amber";
                  return (
                    <div key={i} className={`s1-sq ${zone}`}>
                      {b.toString(16).padStart(2, "0").toUpperCase()}
                    </div>
                  );
                })}
              </div>
              <div className="s1-byte-tag">23 BYTES</div>
            </div>

            <div className="slide-arrow" aria-hidden="true">→</div>

            <div className="s1-card s1-german">
              <div className="s1-urg-pill">
                Dringlichkeit 3 · {germanCard.urgencyTitle}
              </div>
              {germanCard.medicalActive.slice(0, 2).map((m) => (
                <div key={m.field} className={`s1-line level-${m.level}`}>
                  {m.text}
                </div>
              ))}
              <div className="s1-line">
                {germanCard.location.floor} {germanCard.location.ukrainianFloorNote}
              </div>
              <div className="s1-line">
                Aufzug: {germanCard.location.lift}
              </div>
            </div>
          </div>
        </section>
      )}

      {/* Slide S2: Boxes she must fix. */}
      {slide === 2 && (
        <section className="slide-frame">
          <h1 className="slide-headline">Boxes she must fix.</h1>

          <div className="s2-chart-wrap">
            {hasMeasuredScores ? (
              <svg
                viewBox="0 0 880 420"
                className="s2-svg"
                role="img"
                aria-label="Boxes she must fix comparison chart"
              >
                {/* Baseline */}
                <line x1="90" y1="340" x2="800" y2="340" stroke="#2c343d" strokeWidth="2" />

                {/* Base bar */}
                {(() => {
                  const hBase = Math.max(12, (metrics.baseFixes! / maxBar) * 260);
                  const yBase = 340 - hBase;
                  const hPig = Math.max(12, (metrics.pigeonFixes! / maxBar) * 260);
                  const yPig = 340 - hPig;
                  const yTeacher =
                    typeof metrics.teacherFixes === "number"
                      ? 340 - (metrics.teacherFixes / maxBar) * 260
                      : null;

                  return (
                    <>
                      {yTeacher !== null && (
                        <>
                          <line
                            x1="90"
                            y1={yTeacher}
                            x2="800"
                            y2={yTeacher}
                            stroke="#14b8a6"
                            strokeWidth="2.5"
                            strokeDasharray="10 8"
                          />
                          <text
                            x="796"
                            y={yTeacher - 10}
                            textAnchor="end"
                            fill="#14b8a6"
                            fontSize="20"
                            fontFamily="ui-monospace, Menlo, monospace"
                            fontWeight="700"
                          >
                            Cloud teacher {metrics.teacherFixes!.toFixed(2)}
                          </text>
                        </>
                      )}

                      <rect
                        x="180"
                        y={yBase}
                        width="190"
                        height={hBase}
                        rx="10"
                        fill="rgba(239, 68, 68, 0.28)"
                        stroke="#ef4444"
                        strokeWidth="3"
                      />
                      <text
                        x="275"
                        y={yBase - 16}
                        textAnchor="middle"
                        fill="#ffffff"
                        fontSize="44"
                        fontFamily="ui-monospace, Menlo, monospace"
                        fontWeight="800"
                      >
                        {metrics.baseFixes!.toFixed(2)}
                      </text>
                      <text
                        x="275"
                        y="386"
                        textAnchor="middle"
                        fill="#f3f4f6"
                        fontSize="24"
                        fontWeight="700"
                      >
                        Untrained base
                      </text>

                      <rect
                        x="490"
                        y={yPig}
                        width="190"
                        height={hPig}
                        rx="10"
                        fill="rgba(16, 185, 129, 0.28)"
                        stroke="#10b981"
                        strokeWidth="3"
                      />
                      <text
                        x="585"
                        y={yPig - 16}
                        textAnchor="middle"
                        fill="#a7f3d0"
                        fontSize="44"
                        fontFamily="ui-monospace, Menlo, monospace"
                        fontWeight="800"
                      >
                        {metrics.pigeonFixes!.toFixed(2)}
                      </text>
                      <text
                        x="585"
                        y="386"
                        textAnchor="middle"
                        fill="#f3f4f6"
                        fontSize="24"
                        fontWeight="700"
                      >
                        Pigeon offline
                      </text>
                    </>
                  );
                })()}
              </svg>
            ) : (
              <div className="s2-pending">
                <svg
                  viewBox="0 0 880 340"
                  className="s2-svg"
                  role="img"
                  aria-label="Awaiting final measurement chart"
                >
                  <line x1="90" y1="270" x2="790" y2="270" stroke="#2c343d" strokeWidth="2" />
                  <line
                    x1="90"
                    y1="145"
                    x2="790"
                    y2="145"
                    stroke="#14b8a6"
                    strokeWidth="2"
                    strokeDasharray="10 8"
                    opacity="0.55"
                  />
                  <text
                    x="786"
                    y="133"
                    textAnchor="end"
                    fill="#14b8a6"
                    fontSize="18"
                    fontFamily="ui-monospace, Menlo, monospace"
                  >
                    Cloud teacher
                  </text>

                  <rect
                    x="180"
                    y="90"
                    width="190"
                    height="180"
                    rx="10"
                    fill="none"
                    stroke="#ef4444"
                    strokeWidth="2.5"
                    strokeDasharray="8 6"
                    opacity="0.65"
                  />
                  <text
                    x="275"
                    y="314"
                    textAnchor="middle"
                    fill="#9aa4b2"
                    fontSize="24"
                    fontWeight="700"
                  >
                    Untrained base
                  </text>

                  <rect
                    x="490"
                    y="175"
                    width="190"
                    height="95"
                    rx="10"
                    fill="none"
                    stroke="#10b981"
                    strokeWidth="2.5"
                    strokeDasharray="8 6"
                    opacity="0.65"
                  />
                  <text
                    x="585"
                    y="314"
                    textAnchor="middle"
                    fill="#9aa4b2"
                    fontSize="24"
                    fontWeight="700"
                  >
                    Pigeon offline
                  </text>
                </svg>

                <div className="s2-awaiting-pill">Awaiting final measurement</div>
              </div>
            )}
          </div>
        </section>
      )}

      {/* Slide S3: How it reaches a rescuer. */}
      {slide === 3 && (
        <section className="slide-frame">
          <h1 className="slide-headline">How it reaches a rescuer.</h1>

          <div className="s3-flow">
            <div className="s3-node">
              <div className="s3-node-kicker">01</div>
              <div className="s3-node-title">Dark flat</div>
              <div className="s3-node-sub">23 bytes offline</div>
            </div>

            <div className="slide-arrow" aria-hidden="true">→</div>

            <div className="s3-split">
              <div className="s3-node s3-path">
                <div className="s3-node-kicker">PATH A · ZERO SIGNAL</div>
                <div className="s3-node-title">Neighbour to aid point</div>
                <div className="s3-node-sub">Offline QR or 2 s tone</div>
              </div>
              <div className="s3-node s3-path">
                <div className="s3-node-kicker">PATH B · WEAK BAR</div>
                <div className="s3-node-title">1 short SMS</div>
                <div className="s3-node-sub">42 chars · Vonage</div>
              </div>
            </div>

            <div className="slide-arrow" aria-hidden="true">→</div>

            <div className="s3-node s3-hub">
              <div className="s3-node-kicker">03</div>
              <div className="s3-node-title">Dispatch Hub</div>
              <div className="s3-partner-row">
                <span>ClickHouse</span>
                <span>Verify</span>
                <span>Gemini</span>
                <span>Aikido</span>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* Slide S4: Zero words — 23-Square Band alone on #0E1012 charcoal */}
      {slide === 4 && (
        <section className="slide-frame slide-s4">
          <div className="s4-band-stage">
            <div className="s4-grid" aria-label="23-byte band">
              {Array.from(s4Bytes).map((val, idx) => {
                const hex = val.toString(16).padStart(2, "0").toUpperCase();
                let zoneClass = "zone-payload-empty";
                if (idx <= 9) {
                  zoneClass = "zone-header";
                } else if (idx >= 21) {
                  zoneClass = "zone-crc-ok";
                } else if (val !== 0) {
                  zoneClass =
                    (idx === 10 && s4Packet.urgency === 3) ||
                    ((idx === 10 || idx === 11) &&
                      Object.values(s4Packet.medical).includes("critical"))
                      ? "zone-payload-crimson"
                      : "zone-payload-amber";
                }
                return (
                  <div key={idx} className={`s4-cell ${zoneClass}`}>
                    {hex}
                  </div>
                );
              })}
            </div>
          </div>

          <button
            type="button"
            className="s4-chirp-btn"
            disabled={chirping}
            onClick={() => void triggerChirp()}
            title="Play 2-second ggwave chirp (Space)"
            aria-label="Play 2-second chirp"
          >
            {chirping ? "●" : "▶"}
          </button>
        </section>
      )}

      {/* Subtle bottom presenter dock (hidden until hover on S4 so S4 stays zero-words) */}
      <nav
        className={`slides-dock${slide === 4 ? " dock-stealth" : ""}`}
        aria-label="Slide navigation"
      >
        {([1, 2, 3, 4] as const).map((n) => (
          <button
            key={n}
            type="button"
            className={`dock-btn${slide === n ? " active" : ""}`}
            onClick={() => setSlide(n)}
          >
            S{n}
          </button>
        ))}
        <button type="button" className="dock-btn" onClick={onExit}>
          Stage App
        </button>
      </nav>
    </div>
  );
}
