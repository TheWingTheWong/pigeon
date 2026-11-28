import type { PacketV1 } from "@pigeon/codec";
import { TEMPLATES, renderRescueCard, type RenderLang } from "@pigeon/render";

export interface RescueCardProps {
  packet: PacketV1 | null;
  crcValid: boolean;
  errorDetail: string | null;
  lang: RenderLang;
}

export function RescueCard({ packet, crcValid, errorDetail, lang }: RescueCardProps) {
  const t = TEMPLATES[lang];

  if (!crcValid) {
    return (
      <section className="crc-refusal" dir={t.dir} role="alert">
        <span className="crc-refusal-badge">CRC-16 INVALID</span>
        <h1 className="crc-refusal-title">{t.crcErrorTitle}</h1>
        <p className="crc-refusal-hint">{t.crcErrorHint}</p>
        {errorDetail && (
          <code style={{ fontSize: 12, color: "#fca5a5" }}>{errorDetail}</code>
        )}
      </section>
    );
  }

  if (!packet) return null;

  const card = renderRescueCard(packet, lang);

  return (
    <article className="card" dir={card.dir}>
      <div className={`urgency-banner urgency-${card.urgency}`}>
        <div>
          <div className="urgency-kicker">
            {t.ui.urgencyPrefix} {card.urgency} · SCORE {card.triageScore}
          </div>
          <div className="urgency-title">{card.urgencyTitle}</div>
          <div className="urgency-sub">{card.urgencySubtitle}</div>
        </div>
        <span className={`confirm-badge ${card.confirmed ? "ok" : "warn"}`}>
          {card.confirmed ? t.ui.confirmed : t.ui.unconfirmed}
        </span>
      </div>

      {card.didntFitAlert && <div className="alert-strip">{card.didntFitAlert}</div>}

      {card.medicalActive.length > 0 && (
        <div className="section-block">
          <div className="section-label">{t.ui.sections.medical}</div>
          <div className="item-list">
            {card.medicalActive.map((item) => (
              <div key={item.field} className={`item-row level-${item.level}`}>
                <span>{item.text}</span>
                <span className={`level-pill ${item.level}`}>{t.levelTag[item.level]}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {card.hazardsActive.length > 0 && (
        <div className="section-block">
          <div className="section-label">{t.ui.sections.hazards}</div>
          <div className="item-list">
            {card.hazardsActive.map((item) => (
              <div key={item.field} className={`item-row level-${item.level}`}>
                <span>{item.text}</span>
                <span className={`level-pill ${item.level}`}>{t.levelTag[item.level]}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {card.needsActive.length > 0 && (
        <div className="section-block">
          <div className="section-label">{t.ui.sections.needs}</div>
          <div className="item-list">
            {card.needsActive.map((item) => (
              <div key={item.field} className={`item-row level-${item.level}`}>
                <span>{item.text}</span>
                <span className={`level-pill ${item.level}`}>{t.levelTag[item.level]}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="section-block">
        <div className="section-label">{t.ui.sections.location}</div>
        <div className="location-grid">
          {card.location.floor && (
            <div className="loc-tile">
              <div className="loc-k">{t.ui.floorLabel}</div>
              <div className="loc-v">{card.location.floor}</div>
              {card.location.ukrainianFloorNote && (
                <div className="floor-note">{card.location.ukrainianFloorNote}</div>
              )}
            </div>
          )}
          {card.location.people && (
            <div className="loc-tile">
              <div className="loc-k">{t.ui.peopleLabel}</div>
              <div className="loc-v">{card.location.people}</div>
            </div>
          )}
          {card.location.lift && (
            <div className="loc-tile">
              <div className="loc-k">{t.ui.liftLabel}</div>
              <div className="loc-v">{card.location.lift}</div>
            </div>
          )}
          {card.location.mobility && (
            <div className="loc-tile">
              <div className="loc-k">{t.ui.mobilityLabel}</div>
              <div className="loc-v">{card.location.mobility}</div>
            </div>
          )}
          {card.location.buildingPart && (
            <div className="loc-tile">
              <div className="loc-k">{t.ui.buildingPartLabel}</div>
              <div className="loc-v">{card.location.buildingPart}</div>
            </div>
          )}
        </div>
      </div>

      {card.explicitNo.length > 0 && (
        <div className="section-block">
          <div className="section-label">{t.ui.sections.confirmedAbsent}</div>
          <div className="item-list">
            {card.explicitNo.map((item) => (
              <div key={item.field} className="item-row level-no">
                <span>{item.text}</span>
                <span className="level-pill no">{t.levelTag.no}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      <footer className="meta-footer">
        <span>{card.timestampText}</span>
        <span>GPS: {card.gpsText}</span>
        <span>
          {t.ui.senderLangLabel}: {card.flags.senderLangLabel}
        </span>
        {card.flags.callback && <span>{t.ui.callbackAvailable}</span>}
        {card.flags.ackRequested && <span>{t.ui.ackRequested}</span>}
        {card.flags.lowConfidence && <span>{t.ui.lowConfidence}</span>}
      </footer>
    </article>
  );
}
