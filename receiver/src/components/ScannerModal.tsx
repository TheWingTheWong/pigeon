import { useEffect, useRef, useState } from "react";
import jsQR from "jsqr";
import { extractPacketTextFromInput } from "@pigeon/codec";

interface ScannerModalProps {
  mode: "qr" | "paste";
  onDetected: (packetText: string) => void;
  onClose: () => void;
}

interface BarcodeDetectorLike {
  detect(source: HTMLVideoElement): Promise<Array<{ rawValue?: string }>>;
}

declare global {
  interface Window {
    BarcodeDetector?: new (opts?: { formats?: string[] }) => BarcodeDetectorLike;
  }
}

export function ScannerModal({ mode, onDetected, onClose }: ScannerModalProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [pasteValue, setPasteValue] = useState("");
  const [cameraError, setCameraError] = useState<string | null>(null);

  useEffect(() => {
    if (mode !== "qr") return;

    let active = true;
    let stream: MediaStream | null = null;
    let rafId = 0;

    async function startCamera() {
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: "environment" } },
          audio: false,
        });
        if (!active) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        const video = videoRef.current;
        if (!video) return;
        video.srcObject = stream;
        await video.play();

        const nativeDetector =
          typeof window.BarcodeDetector === "function"
            ? new window.BarcodeDetector({ formats: ["qr_code"] })
            : null;

        const scanFrame = async () => {
          if (!active || !videoRef.current) return;
          const v = videoRef.current;
          if (v.readyState >= 2 && v.videoWidth > 0) {
            try {
              if (nativeDetector) {
                const hits = await nativeDetector.detect(v);
                for (const h of hits) {
                  if (h.rawValue && h.rawValue.toUpperCase().includes("PGN1:")) {
                    onDetected(extractPacketTextFromInput(h.rawValue));
                    return;
                  }
                }
              } else if (canvasRef.current) {
                const canvas = canvasRef.current;
                canvas.width = v.videoWidth;
                canvas.height = v.videoHeight;
                const ctx = canvas.getContext("2d", { willReadFrequently: true });
                if (ctx) {
                  ctx.drawImage(v, 0, 0, canvas.width, canvas.height);
                  const img = ctx.getImageData(0, 0, canvas.width, canvas.height);
                  const code = jsQR(img.data, img.width, img.height, {
                    inversionAttempts: "dontInvert",
                  });
                  if (code?.data && code.data.toUpperCase().includes("PGN1:")) {
                    onDetected(extractPacketTextFromInput(code.data));
                    return;
                  }
                }
              }
            } catch {
              // ignore transient frame decode errors
            }
          }
          rafId = requestAnimationFrame(scanFrame);
        };

        rafId = requestAnimationFrame(scanFrame);
      } catch (err) {
        setCameraError(err instanceof Error ? err.message : "Camera unavailable");
      }
    }

    startCamera();

    return () => {
      active = false;
      if (rafId) cancelAnimationFrame(rafId);
      if (stream) stream.getTracks().forEach((t) => t.stop());
    };
  }, [mode, onDetected]);

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true">
      <div className="modal-card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <strong>{mode === "qr" ? "Scan Pigeon QR (Offline)" : "Paste PGN1 Code or Link"}</strong>
          <button type="button" className="tamper-restore" onClick={onClose}>
            Close
          </button>
        </div>

        {mode === "qr" && (
          <>
            {cameraError ? (
              <div className="alert-strip">Camera access failed: {cameraError}</div>
            ) : (
              <video ref={videoRef} className="scanner-video" playsInline muted />
            )}
            <canvas ref={canvasRef} style={{ display: "none" }} />
          </>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!pasteValue.trim()) return;
            onDetected(extractPacketTextFromInput(pasteValue));
          }}
          style={{ display: "flex", flexDirection: "column", gap: 8 }}
        >
          <input
            className="paste-input"
            placeholder="PGN1:2G01GREAKBW8JY98TC0000G20010608C4DTRA"
            value={pasteValue}
            onChange={(e) => setPasteValue(e.target.value)}
            autoFocus={mode === "paste"}
          />
          <button type="submit" className="action-btn primary">
            Decode 23 Bytes
          </button>
        </form>
      </div>
    </div>
  );
}
