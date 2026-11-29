import type { PacketV1 } from "@pigeon/codec";
import { TEMPLATES, renderConfirmationCard, type RenderLang } from "@pigeon/render";

export interface ConfirmationCardProps {
  packet: PacketV1;
  lang: RenderLang;
  onChipClick: (field: string) => void;
  onConfirm: () => void;
}

export function ConfirmationCard({
  packet,
  lang,
  onChipClick,
  onConfirm,
}: ConfirmationCardProps) {
  const card = renderConfirmationCard(packet, lang);
  const t = TEMPLATES[lang];

  return (
    <section className="panel" dir={card.dir} aria-label="Sender confirmation card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
        <div>
          <div className="picker-kicker">
            CONFIRMATION CARD ({t.nativeName}) · READ BACK FROM 23 BYTES
          </div>
          <div style={{ fontSize: 14, color: "#9aa4b2", marginTop: 3 }}>
            Tap any chip to fix it before sending. Any edit clears confirmation.
          </div>
        </div>

        <button
          type="button"
          className={`btn ${card.confirmed ? "btn-confirm" : "btn-primary"}`}
          aria-pressed={card.confirmed}
          title={card.confirmed ? "Click to undo confirmation" : "Confirm 23 bytes"}
          onClick={onConfirm}
        >
          {card.confirmed ? `${t.ui.confirmed} · Undo` : "Confirm 23 Bytes"}
        </button>
      </div>

      <div className="chip-list">
        {card.chips.map((chip) => (
          <button
            key={chip.field}
            type="button"
            className={`confirm-chip level-${chip.level}`}
            onClick={() => onChipClick(chip.field)}
            title={`Click to edit ${chip.field}`}
          >
            <span style={{ opacity: 0.7, fontSize: 12, fontFamily: "var(--font-mono)" }}>
              {chip.label}
            </span>
            <span>{chip.valueText}</span>
          </button>
        ))}
      </div>
    </section>
  );
}
