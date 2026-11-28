import type { PacketV1 } from "@pigeon/codec";

export interface WireStripProps {
  bytes: Uint8Array | null;
  crcValid: boolean;
  packet?: PacketV1 | null;
  tamperedBytes?: number[];
  pulsingBytes?: number[];
  label?: string;
}

function isByteCritical(byteIndex: number, packet?: PacketV1 | null): boolean {
  if (!packet) return false;
  if (byteIndex === 10 && packet.urgency === 3) return true;
  if (byteIndex >= 10 && byteIndex <= 14) {
    // medical critical check
    if (Object.values(packet.medical).includes("critical")) return byteIndex === 10 || byteIndex === 11;
  }
  return false;
}

export function WireStrip({
  bytes,
  crcValid,
  packet,
  tamperedBytes = [],
  pulsingBytes = [],
  label = "23-BYTE BAND",
}: WireStripProps) {
  const tamperedSet = new Set(tamperedBytes);
  const pulsingSet = new Set(pulsingBytes);

  return (
    <section className="wire-strip-wrap" aria-label={label}>
      <div className="wire-strip-legend">
        <span>{label}</span>
        <span className="wire-legend-group">
          <span className="legend-dot" style={{ background: "#64748B" }} />
          00–09 TIME+GPS
        </span>
        <span className="wire-legend-group">
          <span className="legend-dot" style={{ background: "#F59E0B" }} />
          10–20 RESCUE STATE
        </span>
        <span className="wire-legend-group">
          <span
            className="legend-dot"
            style={{ background: crcValid ? "#10B981" : "#EF4444" }}
          />
          21–22 {crcValid ? "SEAL OK" : "SEAL BROKEN"}
        </span>
      </div>

      <div className="wire-grid">
        {Array.from({ length: 23 }, (_, idx) => {
          const val = bytes ? bytes[idx] : undefined;
          const hex = val !== undefined ? val.toString(16).padStart(2, "0").toUpperCase() : "--";
          const isTampered = tamperedSet.has(idx);
          const isPulsing = pulsingSet.has(idx);

          let zoneClass = "zone-payload-empty";
          if (idx <= 9) {
            zoneClass = "zone-header";
          } else if (idx >= 21) {
            zoneClass = crcValid ? "zone-crc-ok" : "zone-crc-bad";
          } else if (val !== undefined && val !== 0) {
            zoneClass = isByteCritical(idx, packet)
              ? "zone-payload-crimson"
              : "zone-payload-amber";
          }

          return (
            <div
              key={idx}
              className={`wire-cell ${zoneClass}${isTampered ? " tampered" : ""}${isPulsing ? " pulsing" : ""}`}
              title={`Byte ${idx.toString().padStart(2, "0")}: 0x${hex}`}
            >
              <span className="wire-cell-idx">{idx.toString().padStart(2, "0")}</span>
              <span className="wire-cell-hex">{hex}</span>
            </div>
          );
        })}
      </div>
    </section>
  );
}
