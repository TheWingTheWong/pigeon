import {
  PACKET_BASE32_LENGTH,
  PACKET_PREFIX,
  base32CharToByteIndices,
  nextCrockfordSymbol,
} from "@pigeon/codec";

export interface TamperControlProps {
  originalText: string;
  tamperedIndex: number | null;
  onToggleTamper: (index: number | null, modifiedText: string, touchedBytes: number[]) => void;
}

export function TamperControl({
  originalText,
  tamperedIndex,
  onToggleTamper,
}: TamperControlProps) {
  const clean = originalText.trim().toUpperCase();
  if (!clean.startsWith(PACKET_PREFIX)) return null;
  const body = clean.slice(PACKET_PREFIX.length);
  if (body.length !== PACKET_BASE32_LENGTH) return null;

  const chars = body.split("");

  function handleTileClick(idx: number) {
    if (tamperedIndex === idx) {
      onToggleTamper(null, clean, []);
      return;
    }
    const nextChar = nextCrockfordSymbol(chars[idx]!);
    const modified =
      PACKET_PREFIX + body.slice(0, idx) + nextChar + body.slice(idx + 1);
    const touched = base32CharToByteIndices(idx);
    onToggleTamper(idx, modified, touched);
  }

  return (
    <section className="tamper-box" aria-label="CRC Integrity Tamper Test">
      <div className="tamper-head">
        <span className="tamper-title">
          Tap any character to test CRC-16 tamper rejection
        </span>
        {tamperedIndex !== null && (
          <button
            type="button"
            className="tamper-restore"
            onClick={() => onToggleTamper(null, clean, [])}
          >
            Restore original
          </button>
        )}
      </div>

      <div className="tamper-tiles">
        <span className="tamper-prefix">{PACKET_PREFIX}</span>
        {chars.map((ch, idx) => {
          const isTampered = tamperedIndex === idx;
          const displayChar = isTampered ? nextCrockfordSymbol(ch) : ch;
          return (
            <button
              key={idx}
              type="button"
              className={`tamper-tile${isTampered ? " tampered" : ""}`}
              onClick={() => handleTileClick(idx)}
              aria-pressed={isTampered}
              title={
                isTampered
                  ? `Tap to restore '${ch}'`
                  : `Tap to tamper char ${idx + 1} ('${ch}' -> '${nextCrockfordSymbol(ch)}')`
              }
            >
              {displayChar}
            </button>
          );
        })}
      </div>
    </section>
  );
}
