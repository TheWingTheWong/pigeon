import { useEffect, useState } from "react";
import QRCode from "qrcode";
import type { PacketV1 } from "@pigeon/codec";
import { playPacketChirp } from "../acoustic.js";
import { WireStrip } from "./WireStrip.js";

export interface TransmitPanelProps {
  packet: PacketV1;
  packetText: string;
  packetBytes: Uint8Array;
  receiverHost: string;
  onReceiverHostChange: (host: string) => void;
}

export function TransmitPanel({
  packet,
  packetText,
  packetBytes,
  receiverHost,
  onReceiverHostChange,
}: TransmitPanelProps) {
  const [rawQrUrl, setRawQrUrl] = useState<string>("");
  const [roomQrUrl, setRoomQrUrl] = useState<string>("");
  const [showRoomModal, setShowRoomModal] = useState(false);
  const [chirping, setChirping] = useState(false);
  const [chirpStatus, setChirpStatus] = useState<string | null>(null);

  const normalizedHost = receiverHost.replace(/\/$/, "");
  const roomLink = `${normalizedHost}/r#${packetText}`;

  useEffect(() => {
    let cancelled = false;
    // Raw Offline QR: uppercase Alphanumeric Mode
    QRCode.toDataURL(packetText, {
      errorCorrectionLevel: "M",
      margin: 2,
      width: 320,
      color: { dark: "#000000", light: "#ffffff" },
    })
      .then((url) => {
        if (!cancelled) setRawQrUrl(url);
      })
      .catch(() => {});

    QRCode.toDataURL(roomLink, {
      errorCorrectionLevel: "M",
      margin: 2,
      width: 560,
      color: { dark: "#000000", light: "#ffffff" },
    })
      .then((url) => {
        if (!cancelled) setRoomQrUrl(url);
      })
      .catch(() => {});

    return () => {
      cancelled = true;
    };
  }, [packetText, roomLink]);

  useEffect(() => {
    if (!showRoomModal) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setShowRoomModal(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [showRoomModal]);

  async function handleChirp() {
    if (chirping) return;
    setChirping(true);
    setChirpStatus("Playing 3-second chirp (raw 23 bytes)...");
    try {
      const ms = await playPacketChirp(packetBytes);
      setChirpStatus(`Sent 23 bytes (${(ms / 1000).toFixed(2)} s audible ggwave)`);
    } catch (err) {
      setChirpStatus(err instanceof Error ? err.message : "Audio playback failed");
    } finally {
      setChirping(false);
    }
  }

  return (
    <>
      <section className="panel" aria-label="Transmit 23-byte packet">
        <div className="picker-top">
          <span className="picker-kicker">TRANSMIT · 23 BYTES · 42 GSM-7 CHARS</span>
          <span className="status-pill">
            {packet.flags.sender_confirmed ? "CONFIRMED" : "UNCONFIRMED DRAFT"}
          </span>
        </div>

        <div className="qr-box">
          {rawQrUrl && (
            <img
              src={rawQrUrl}
              alt="Raw offline Pigeon QR code"
              className="qr-img"
            />
          )}

          <div style={{ flex: 1, minWidth: 200, display: "flex", flexDirection: "column", gap: 10 }}>
            <div className="packet-code">{packetText}</div>

            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => setShowRoomModal(true)}
              >
                Whole-Room QR
              </button>
              <button
                type="button"
                className="btn"
                disabled={chirping}
                onClick={() => void handleChirp()}
              >
                {chirping ? "Playing Chirp..." : "Play 3s Audio Chirp (23B)"}
              </button>
            </div>

            {chirpStatus && (
              <div style={{ fontSize: 12, fontFamily: "var(--font-mono)", color: "#9aa4b2" }}>
                {chirpStatus}
              </div>
            )}

            <div style={{ fontSize: 12, color: "#9aa4b2", lineHeight: 1.4 }}>
              On phone: open receiver, tap Listen (Mic), then click Play 3s Audio Chirp here — or scan either QR code.
            </div>

            <label className="settings-bar">
              <span>Room QR Host:</span>
              <input
                className="settings-input"
                style={{ flex: 1, minWidth: 180 }}
                value={receiverHost}
                onChange={(e) => onReceiverHostChange(e.target.value)}
                placeholder="https://pigeon-receiver.vercel.app"
              />
            </label>
          </div>
        </div>
      </section>

      {showRoomModal && (
        <div className="room-qr-overlay" role="dialog" aria-modal="true">
          <h2 className="room-qr-title">Scan. Read it in your language.</h2>
          {roomQrUrl && (
            <img
              src={roomQrUrl}
              alt="Whole-room auditorium fragment QR code"
              className="room-qr-img"
            />
          )}
          <div style={{ width: "min(1120px, 95vw)" }}>
            <WireStrip bytes={packetBytes} crcValid={true} packet={packet} />
          </div>
          <div className="packet-code" style={{ maxWidth: "90vw" }}>
            {roomLink}
          </div>
          <button
            type="button"
            className="btn"
            onClick={() => setShowRoomModal(false)}
          >
            Close (Esc)
          </button>
        </div>
      )}
    </>
  );
}
