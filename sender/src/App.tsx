import { useEffect, useMemo, useRef, useState } from "react";
import {
  BUILDING_PART_VALUES,
  LIFT_VALUES,
  MOBILITY_VALUES,
  encodePacket,
  extractionToPacket,
  fieldToByteIndices,
  type ExtractionV1,
  type HazardKey,
  type MedicalKey,
  type NeedKey,
  type SenderLang,
  type SparseLevel,
} from "@pigeon/codec";
import type { RenderLang } from "@pigeon/render";
import {
  OLENA_DEMO_META,
  STAGE_CARDS,
  buildOlenaScenario,
  type StageCardId,
} from "./scenarios.js";
import { emptyExtraction, partialToFullExtraction } from "./partialJson.js";
import { checkLlamaHealth, streamExtractionFromLlama } from "./llamaClient.js";
import { StreamingForm } from "./components/StreamingForm.js";
import { WireStrip } from "./components/WireStrip.js";
import { ConfirmationCard } from "./components/ConfirmationCard.js";
import { TransmitPanel } from "./components/TransmitPanel.js";
import { DiffTheatre } from "./components/DiffTheatre.js";
import { StageSlides } from "./components/StageSlides.js";

const DEFAULT_TUNED_URL = "http://127.0.0.1:8080";
const DEFAULT_BASE_URL = "http://127.0.0.1:8081";
const DEFAULT_RECEIVER_HOST = "https://pigeon-receiver.vercel.app";

const CYCLE_ORDER: Array<SparseLevel | undefined> = [undefined, "yes", "critical", "no"];
function nextSparse(cur: SparseLevel | undefined): SparseLevel | undefined {
  return CYCLE_ORDER[(CYCLE_ORDER.indexOf(cur) + 1) % CYCLE_ORDER.length];
}

export function App() {
  const [mode, setMode] = useState<"stage" | "custom">("stage");
  const [floor, setFloor] = useState<number>(4);
  const [card, setCard] = useState<StageCardId>("pen_empty");
  const [customText, setCustomText] = useState<string>("");
  const [customLang, setCustomLang] = useState<RenderLang>("uk");

  const [tunedUrl, setTunedUrl] = useState(DEFAULT_TUNED_URL);
  const [baseUrl, setBaseUrl] = useState(DEFAULT_BASE_URL);
  const [receiverHost, setReceiverHost] = useState(DEFAULT_RECEIVER_HOST);
  const [tunedOnline, setTunedOnline] = useState<boolean | null>(null);

  const [extraction, setExtraction] = useState<ExtractionV1>(() => emptyExtraction());
  const [hasExtracted, setHasExtracted] = useState(false);
  const [urgencyVisible, setUrgencyVisible] = useState(false);
  const [senderConfirmed, setSenderConfirmed] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const [streamError, setStreamError] = useState<string | null>(null);
  const [elapsedMs, setElapsedMs] = useState<number | null>(null);

  const [pulsingFields, setPulsingFields] = useState<string[]>([]);
  const [pulsingBytes, setPulsingBytes] = useState<number[]>([]);
  const [view, setView] = useState<"stage" | "diff" | "slides">("stage");

  const abortRef = useRef<AbortController | null>(null);
  const pulseTimerRef = useRef<number | null>(null);

  const scenario = useMemo(() => buildOlenaScenario(floor, card), [floor, card]);
  const activeSourceText = mode === "stage" ? scenario.ukrainianText : customText;
  const activeLang: RenderLang = mode === "stage" ? "uk" : customLang;

  useEffect(() => {
    void checkLlamaHealth(tunedUrl).then(setTunedOnline);
  }, [tunedUrl]);

  // Reset form when judge changes floor or card so stream starts visibly clean
  function handleStageChange(nextFloor: number, nextCard: StageCardId) {
    setFloor(nextFloor);
    setCard(nextCard);
    setExtraction(emptyExtraction());
    setHasExtracted(false);
    setUrgencyVisible(false);
    setSenderConfirmed(false);
    setStreamError(null);
    setElapsedMs(null);
  }

  function triggerPulse(fields: string[]) {
    if (fields.length === 0) return;
    const bytes = Array.from(new Set(fields.flatMap((f) => fieldToByteIndices(f))));
    setPulsingFields(fields);
    setPulsingBytes(bytes);
    if (pulseTimerRef.current) window.clearTimeout(pulseTimerRef.current);
    pulseTimerRef.current = window.setTimeout(() => {
      setPulsingFields([]);
      setPulsingBytes([]);
    }, 420);
  }

  async function handleReadLive() {
    if (!activeSourceText.trim()) return;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setStreaming(true);
    setStreamError(null);
    setSenderConfirmed(false);
    setExtraction(emptyExtraction());
    setUrgencyVisible(false);
    setHasExtracted(true);
    setElapsedMs(null);

    try {
      const res = await streamExtractionFromLlama({
        baseUrl: tunedUrl,
        message: activeSourceText,
        signal: controller.signal,
        onPartial: (partial, changedFields) => {
          setExtraction(partialToFullExtraction(partial));
          if (partial.urgency !== undefined) setUrgencyVisible(true);
          if (changedFields.length > 0) triggerPulse(changedFields);
        },
      });
      setExtraction(res.extraction);
      setUrgencyVisible(true);
      setElapsedMs(res.elapsedMs);
      setTunedOnline(true);
      triggerPulse(["urgency", "crc16"]);
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setStreamError(
          err instanceof Error
            ? `Local model server (${tunedUrl}) unreachable: ${err.message}`
            : "Local model server unreachable"
        );
        setTunedOnline(false);
      }
    } finally {
      setStreaming(false);
    }
  }

  function handleEditExtraction(next: ExtractionV1, editedField: string) {
    setExtraction(next);
    setHasExtracted(true);
    setUrgencyVisible(true);
    setSenderConfirmed(false); // SPEC.md §1.1: sender_confirmed cleared on any edit
    triggerPulse([editedField]);
  }

  function handleConfirmationChipClick(field: string) {
    if (field.startsWith("medical.")) {
      const k = field.slice("medical.".length) as MedicalKey;
      const medical = { ...extraction.medical };
      const nv = nextSparse(medical[k]);
      if (nv === undefined) delete medical[k];
      else medical[k] = nv;
      handleEditExtraction({ ...extraction, medical }, field);
    } else if (field.startsWith("hazards.")) {
      const k = field.slice("hazards.".length) as HazardKey;
      const hazards = { ...extraction.hazards };
      const nv = nextSparse(hazards[k]);
      if (nv === undefined) delete hazards[k];
      else hazards[k] = nv;
      handleEditExtraction({ ...extraction, hazards }, field);
    } else if (field.startsWith("needs.")) {
      const k = field.slice("needs.".length) as NeedKey;
      const needs = { ...extraction.needs };
      const nv = nextSparse(needs[k]);
      if (nv === undefined) delete needs[k];
      else needs[k] = nv;
      handleEditExtraction({ ...extraction, needs }, field);
    } else if (field === "didnt_fit") {
      handleEditExtraction({ ...extraction, didnt_fit: !extraction.didnt_fit }, field);
    } else if (field === "urgency") {
      handleEditExtraction(
        { ...extraction, urgency: ((extraction.urgency + 1) % 4) as ExtractionV1["urgency"] },
        field
      );
    } else if (field === "people") {
      const next =
        extraction.people === null ? 1 : extraction.people >= 15 ? null : extraction.people + 1;
      handleEditExtraction({ ...extraction, people: next }, field);
    } else if (field === "floor") {
      const next =
        extraction.floor === null ? 0 : extraction.floor >= 12 ? null : extraction.floor + 1;
      handleEditExtraction({ ...extraction, floor: next }, field);
    } else if (field === "lift") {
      const idx = LIFT_VALUES.indexOf(extraction.lift);
      handleEditExtraction(
        { ...extraction, lift: LIFT_VALUES[(idx + 1) % LIFT_VALUES.length]! },
        field
      );
    } else if (field === "mobility") {
      const idx = MOBILITY_VALUES.indexOf(extraction.mobility);
      handleEditExtraction(
        { ...extraction, mobility: MOBILITY_VALUES[(idx + 1) % MOBILITY_VALUES.length]! },
        field
      );
    } else if (field === "building_part") {
      const idx = BUILDING_PART_VALUES.indexOf(extraction.building_part);
      handleEditExtraction(
        {
          ...extraction,
          building_part: BUILDING_PART_VALUES[(idx + 1) % BUILDING_PART_VALUES.length]!,
        },
        field
      );
    }
  }

  const packet = useMemo(
    () =>
      extractionToPacket(extraction, {
        timestamp_unix_s: OLENA_DEMO_META.timestamp_unix_s,
        lat: OLENA_DEMO_META.lat,
        lon: OLENA_DEMO_META.lon,
        sender_confirmed: senderConfirmed,
        sender_lang: activeLang as SenderLang,
      }),
    [extraction, senderConfirmed, activeLang]
  );

  const encoded = useMemo(() => encodePacket(packet), [packet]);

  if (view === "slides") {
    return (
      <StageSlides
        activePacket={hasExtracted ? packet : undefined}
        activePacketBytes={hasExtracted ? encoded.bytes : undefined}
        activePacketText={hasExtracted ? encoded.text : undefined}
        onExit={() => setView("stage")}
      />
    );
  }

  return (
    <main className="stage-shell">
      <header className="stage-header">
        <div className="stage-brand">
          <h1 className="stage-title">Pigeon</h1>
          <span className="status-pill offline">OFFLINE</span>
          <span className="status-pill">
            {tunedOnline === true
              ? "LOCAL MODEL :8080 READY"
              : tunedOnline === false
                ? "SERVER :8080 OFFLINE"
                : "CHECKING :8080"}
          </span>
          {elapsedMs !== null && <span className="status-pill">{elapsedMs} ms</span>}
        </div>

        <div className="header-controls">
          <div className="mode-switch" role="tablist" aria-label="Workspace view">
            <button
              type="button"
              role="tab"
              aria-selected={view === "stage"}
              className={`mode-tab${view === "stage" ? " active" : ""}`}
              onClick={() => setView("stage")}
            >
              Stage App
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={view === "diff"}
              className={`mode-tab${view === "diff" ? " active-diff" : ""}`}
              onClick={() => setView(view === "diff" ? "stage" : "diff")}
            >
              {view === "diff" ? "Fine-tune: OFF" : "Diff Theatre"}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={false}
              className="mode-tab"
              onClick={() => setView("slides")}
            >
              Slides S1–S4
            </button>
          </div>

          <button
            type="button"
            className={`btn${mode === "custom" ? " btn-primary" : ""}`}
            onClick={() => setMode(mode === "stage" ? "custom" : "stage")}
          >
            {mode === "stage" ? "Type Your Own (5 Langs)" : "Back to Preset Demo"}
          </button>
        </div>
      </header>

      {/* Stage Picker */}
      <section className="panel" aria-label="Source message">
        <div className="picker-top">
          <span className="picker-kicker">
            {mode === "stage"
              ? `OLENA PRESET · ${new TextEncoder().encode(activeSourceText).length} BYTES TEXT → 23 BYTES PACKET (${(new TextEncoder().encode(activeSourceText).length / 23).toFixed(1)}x SMALLER)`
              : `TYPE YOUR OWN MESSAGE · ${new TextEncoder().encode(activeSourceText).length} BYTES TEXT → 23 BYTES PACKET`}
          </span>

          {mode === "stage" ? (
            <div className="picker-controls">
              <div className="floor-stepper" aria-label="Floor stepper">
                <button
                  type="button"
                  className="stepper-btn"
                  disabled={floor <= 2 || streaming}
                  onClick={() => handleStageChange(floor - 1, card)}
                >
                  −
                </button>
                <span className="stepper-val">Floor {floor}</span>
                <button
                  type="button"
                  className="stepper-btn"
                  disabled={floor >= 12 || streaming}
                  onClick={() => handleStageChange(floor + 1, card)}
                >
                  +
                </button>
              </div>

              <div className="card-group" role="group" aria-label="Condition cards">
                {STAGE_CARDS.map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    disabled={streaming}
                    className={`card-btn${card === opt.id ? " selected" : ""}`}
                    onClick={() => handleStageChange(floor, opt.id)}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>

              <button
                type="button"
                className="btn btn-primary"
                disabled={streaming}
                onClick={() => void handleReadLive()}
              >
                {streaming ? "Compressing..." : "Compress to 23 Bytes"}
              </button>
            </div>
          ) : (
            <div className="picker-controls">
              <select
                className="settings-input"
                value={customLang}
                onChange={(e) => setCustomLang(e.target.value as RenderLang)}
              >
                <option value="en">English (en)</option>
                <option value="de">German (de)</option>
                <option value="uk">Ukrainian (uk)</option>
                <option value="tr">Turkish (tr)</option>
                <option value="ar">Arabic (ar)</option>
              </select>
              <button
                type="button"
                className="btn btn-primary"
                disabled={streaming || !customText.trim()}
                onClick={() => void handleReadLive()}
              >
                {streaming ? "Compressing..." : "Compress to 23 Bytes"}
              </button>
            </div>
          )}
        </div>

        {mode === "stage" ? (
          <div className="source-message-box">
            <div className="source-uk">{scenario.ukrainianText}</div>
            <div className="source-gloss">{scenario.englishGloss}</div>
          </div>
        ) : (
          <textarea
            className="custom-textarea"
            placeholder="Type any emergency message in German, English, Ukrainian, Turkish, or Arabic..."
            value={customText}
            onChange={(e) => setCustomText(e.target.value)}
          />
        )}

        {streamError && (
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10, flexWrap: "wrap" }}>
            <span className="status-pill warn">{streamError}</span>
          </div>
        )}
      </section>

      {view === "diff" ? (
        <DiffTheatre
          sourceMessage={activeSourceText}
          englishGloss={mode === "stage" ? scenario.englishGloss : customText}
          gold={scenario.gold}
          tunedUrl={tunedUrl}
          baseUrl={baseUrl}
          stageCard={mode === "stage" ? card : undefined}
          stageFloor={mode === "stage" ? floor : undefined}
          initialPigeonExtraction={hasExtracted ? extraction : null}
          onClose={() => setView("stage")}
        />
      ) : (
        <>
          <StreamingForm
            extraction={extraction}
            streaming={streaming}
            urgencyVisible={urgencyVisible}
            pulsingFields={pulsingFields}
            onEditExtraction={handleEditExtraction}
          />

          <WireStrip
            bytes={hasExtracted ? encoded.bytes : null}
            crcValid={true}
            packet={hasExtracted ? packet : null}
            pulsingBytes={pulsingBytes}
          />

          <div className="bottom-split">
            <ConfirmationCard
              packet={packet}
              lang={activeLang}
              onChipClick={handleConfirmationChipClick}
              onConfirm={() => {
                setHasExtracted(true);
                setUrgencyVisible(true);
                setSenderConfirmed((prev) => !prev);
                triggerPulse(["sender_confirmed", "crc16"]);
              }}
            />

            <TransmitPanel
              packet={packet}
              packetText={encoded.text}
              packetBytes={encoded.bytes}
              receiverHost={receiverHost}
              onReceiverHostChange={setReceiverHost}
            />
          </div>
        </>
      )}

      <footer className="settings-bar">
        <span>Tuned endpoint:</span>
        <input
          className="settings-input"
          value={tunedUrl}
          onChange={(e) => setTunedUrl(e.target.value)}
        />
        <span>Base endpoint:</span>
        <input
          className="settings-input"
          value={baseUrl}
          onChange={(e) => setBaseUrl(e.target.value)}
        />
        <span>23-byte hex: {encoded.hex}</span>
      </footer>
    </main>
  );
}
