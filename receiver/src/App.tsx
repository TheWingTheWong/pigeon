import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  PacketError,
  decodePacket,
  decodePacketTextToBytes,
  extractPacketTextFromInput,
  type PacketV1,
} from "@pigeon/codec";
import { RENDER_LANGS, TEMPLATES, detectBrowserLang, type RenderLang } from "@pigeon/render";
import { WireStrip } from "./components/WireStrip.js";
import { RescueCard } from "./components/RescueCard.js";
import { TamperControl } from "./components/TamperControl.js";
import { ScannerModal } from "./components/ScannerModal.js";
import { startAcousticListener, type AcousticListenerHandle } from "./acoustic.js";

const OLENA_GOLDEN_TEXT = "PGN1:2G01GREAKBW8JY98TC0000G20010608C4DTRA";

function readHashPacket(): string | null {
  const hash = window.location.hash.replace(/^#/, "").trim();
  if (!hash) return null;
  const extracted = extractPacketTextFromInput(decodeURIComponent(hash));
  return extracted.startsWith("PGN1:") ? extracted : null;
}

export function App() {
  const [lang, setLang] = useState<RenderLang>(() => detectBrowserLang(navigator.language));
  const [originalText, setOriginalText] = useState<string | null>(() => readHashPacket());
  const [activeText, setActiveText] = useState<string | null>(() => readHashPacket());
  const [tamperedIndex, setTamperedIndex] = useState<number | null>(null);
  const [tamperedBytes, setTamperedBytes] = useState<number[]>([]);
  const [modalMode, setModalMode] = useState<"qr" | "paste" | null>(null);
  const [listening, setListening] = useState(false);
  const [audioError, setAudioError] = useState<string | null>(null);
  const listenerRef = useRef<AcousticListenerHandle | null>(null);

  const loadPacketText = useCallback((text: string) => {
    const clean = extractPacketTextFromInput(text);
    setOriginalText(clean);
    setActiveText(clean);
    setTamperedIndex(null);
    setTamperedBytes([]);
    setModalMode(null);
    setAudioError(null);
    if (window.location.hash !== `#${clean}`) {
      window.history.replaceState(null, "", `#${clean}`);
    }
  }, []);

  useEffect(() => {
    const onHashChange = () => {
      const fromHash = readHashPacket();
      if (fromHash) {
        setOriginalText(fromHash);
        setActiveText(fromHash);
        setTamperedIndex(null);
        setTamperedBytes([]);
      }
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  useEffect(() => {
    return () => {
      listenerRef.current?.stop();
    };
  }, []);

  const decoded = useMemo<{
    packet: PacketV1 | null;
    bytes: Uint8Array | null;
    crcValid: boolean;
    errorDetail: string | null;
  }>(() => {
    if (!activeText) {
      return { packet: null, bytes: null, crcValid: true, errorDetail: null };
    }
    try {
      const res = decodePacket(activeText);
      return { packet: res.packet, bytes: res.bytes, crcValid: true, errorDetail: null };
    } catch (err) {
      // Attempt to show the raw 23 bytes on the Band even when CRC fails
      let rawBytes: Uint8Array | null = null;
      try {
        rawBytes = decodePacketTextToBytes(activeText);
      } catch {
        // When the trailing padding bit was tampered (char 36), fall back to original bytes for visual display
        if (originalText) {
          try {
            rawBytes = decodePacketTextToBytes(originalText);
          } catch {
            rawBytes = null;
          }
        }
      }
      return {
        packet: null,
        bytes: rawBytes,
        crcValid: false,
        errorDetail: err instanceof PacketError ? `${err.code}: ${err.message}` : String(err),
      };
    }
  }, [activeText, originalText]);

  async function toggleAudioListen() {
    if (listening) {
      listenerRef.current?.stop();
      listenerRef.current = null;
      setListening(false);
      return;
    }
    setAudioError(null);
    try {
      const handle = await startAcousticListener(
        (text) => {
          handle.stop();
          listenerRef.current = null;
          setListening(false);
          loadPacketText(text);
        },
        (msg) => setAudioError(msg)
      );
      listenerRef.current = handle;
      setListening(true);
    } catch (err) {
      setAudioError(err instanceof Error ? err.message : "Microphone unavailable");
      setListening(false);
    }
  }

  return (
    <main className="app-shell">
      <header className="top-bar">
        <div className="brand-row">
          <span className="brand-title">Pigeon</span>
          <span className="pill pill-offline">OFFLINE</span>
          <span className="pill pill-zero-ai">ZERO AI</span>
        </div>

        <nav className="lang-bar" aria-label="Display language">
          {RENDER_LANGS.map((code) => (
            <button
              key={code}
              type="button"
              className={`lang-btn${lang === code ? " active" : ""}`}
              onClick={() => setLang(code)}
              aria-pressed={lang === code}
            >
              {TEMPLATES[code].shortLabel}
            </button>
          ))}
        </nav>
      </header>

      <WireStrip
        bytes={decoded.bytes}
        crcValid={decoded.crcValid}
        packet={decoded.packet}
        tamperedBytes={tamperedBytes}
      />

      <div className="action-bar">
        <button
          type="button"
          className="action-btn primary"
          onClick={() => setModalMode("qr")}
        >
          Scan QR
        </button>
        <button
          type="button"
          className={`action-btn${listening ? " listening" : ""}`}
          onClick={() => void toggleAudioListen()}
        >
          {listening ? "Listening..." : "Audio Chirp"}
        </button>
        <button
          type="button"
          className="action-btn"
          onClick={() => setModalMode("paste")}
        >
          Paste Code
        </button>
      </div>

      {audioError && <div className="alert-strip">{audioError}</div>}

      {activeText ? (
        <>
          <RescueCard
            packet={decoded.packet}
            crcValid={decoded.crcValid}
            errorDetail={decoded.errorDetail}
            lang={lang}
          />
          {originalText && (
            <TamperControl
              originalText={originalText}
              tamperedIndex={tamperedIndex}
              onToggleTamper={(idx, modText, bytes) => {
                setTamperedIndex(idx);
                setActiveText(modText);
                setTamperedBytes(bytes);
              }}
            />
          )}
        </>
      ) : (
        <section className="empty-state">
          <strong style={{ fontSize: 18 }}>Ready for 23-byte packet</strong>
          <span style={{ color: "#9aa4b2", fontSize: 14, maxWidth: 420 }}>
            Scan a Pigeon QR code, listen for a 2-second chirp, or open a link with
            #PGN1:... in the fragment. Zero bytes are ever sent to any server.
          </span>
          <button
            type="button"
            className="action-btn"
            onClick={() => loadPacketText(OLENA_GOLDEN_TEXT)}
          >
            Load Verified Golden Vector
          </button>
        </section>
      )}

      {modalMode && (
        <ScannerModal
          mode={modalMode}
          onDetected={loadPacketText}
          onClose={() => setModalMode(null)}
        />
      )}
    </main>
  );
}
