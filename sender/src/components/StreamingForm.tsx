import {
  BUILDING_PART_VALUES,
  HAZARD_SCHEMA_KEYS,
  LIFT_VALUES,
  MEDICAL_SCHEMA_KEYS,
  MOBILITY_VALUES,
  NEED_SCHEMA_KEYS,
  type ExtractionV1,
  type HazardKey,
  type MedicalKey,
  type NeedKey,
  type SparseLevel,
  type Urgency,
} from "@pigeon/codec";
import { TEMPLATES } from "@pigeon/render";

export interface StreamingFormProps {
  extraction: ExtractionV1;
  streaming: boolean;
  urgencyVisible: boolean;
  pulsingFields: string[];
  onEditExtraction: (next: ExtractionV1, editedField: string) => void;
}

const CYCLE_ORDER: Array<SparseLevel | undefined> = [undefined, "yes", "critical", "no"];

function nextSparse(cur: SparseLevel | undefined): SparseLevel | undefined {
  const idx = CYCLE_ORDER.indexOf(cur);
  return CYCLE_ORDER[(idx + 1) % CYCLE_ORDER.length];
}

export function StreamingForm({
  extraction,
  streaming,
  urgencyVisible,
  pulsingFields,
  onEditExtraction,
}: StreamingFormProps) {
  const en = TEMPLATES.en;
  const pulseSet = new Set(pulsingFields);

  function toggleMedical(key: MedicalKey) {
    const nextVal = nextSparse(extraction.medical[key]);
    const medical = { ...extraction.medical };
    if (nextVal === undefined) delete medical[key];
    else medical[key] = nextVal;
    onEditExtraction({ ...extraction, medical }, `medical.${key}`);
  }

  function toggleHazard(key: HazardKey) {
    const nextVal = nextSparse(extraction.hazards[key]);
    const hazards = { ...extraction.hazards };
    if (nextVal === undefined) delete hazards[key];
    else hazards[key] = nextVal;
    onEditExtraction({ ...extraction, hazards }, `hazards.${key}`);
  }

  function toggleNeed(key: NeedKey) {
    const nextVal = nextSparse(extraction.needs[key]);
    const needs = { ...extraction.needs };
    if (nextVal === undefined) delete needs[key];
    else needs[key] = nextVal;
    onEditExtraction({ ...extraction, needs }, `needs.${key}`);
  }

  function cyclePeople() {
    const next = extraction.people === null ? 1 : extraction.people >= 15 ? null : extraction.people + 1;
    onEditExtraction({ ...extraction, people: next }, "people");
  }

  function cycleFloor() {
    const next = extraction.floor === null ? 0 : extraction.floor >= 12 ? null : extraction.floor + 1;
    onEditExtraction({ ...extraction, floor: next }, "floor");
  }

  function cycleMobility() {
    const idx = MOBILITY_VALUES.indexOf(extraction.mobility);
    const next = MOBILITY_VALUES[(idx + 1) % MOBILITY_VALUES.length]!;
    onEditExtraction({ ...extraction, mobility: next }, "mobility");
  }

  function cycleBuildingPart() {
    const idx = BUILDING_PART_VALUES.indexOf(extraction.building_part);
    const next = BUILDING_PART_VALUES[(idx + 1) % BUILDING_PART_VALUES.length]!;
    onEditExtraction({ ...extraction, building_part: next }, "building_part");
  }

  function cycleLift() {
    const idx = LIFT_VALUES.indexOf(extraction.lift);
    const next = LIFT_VALUES[(idx + 1) % LIFT_VALUES.length]!;
    onEditExtraction({ ...extraction, lift: next }, "lift");
  }

  function toggleDidntFit() {
    onEditExtraction({ ...extraction, didnt_fit: !extraction.didnt_fit }, "didnt_fit");
  }

  function cycleUrgency() {
    const next = ((extraction.urgency + 1) % 4) as Urgency;
    onEditExtraction({ ...extraction, urgency: next }, "urgency");
  }

  const urgencyClass = !urgencyVisible
    ? "state-unknown"
    : extraction.urgency === 3
      ? "state-critical"
      : extraction.urgency >= 1
        ? "state-yes"
        : "state-no";

  return (
    <section className="panel" aria-label="Streaming 39-field rescue form">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
        <span className="picker-kicker">
          39 STRUCTURED FIELDS {streaming ? "· STREAMING LIVE" : "· CLICK ANY BOX TO EDIT"}
        </span>
        <div className="form-legend">
          <span className="swatch">
            <span className="swatch-box" style={{ borderStyle: "dashed", borderColor: "#475569" }} />
            not said
          </span>
          <span className="swatch">
            <span className="swatch-box" style={{ background: "rgba(20,184,166,0.3)", borderColor: "#14b8a6" }} />
            no
          </span>
          <span className="swatch">
            <span className="swatch-box" style={{ background: "rgba(245,158,11,0.3)", borderColor: "#f59e0b" }} />
            yes
          </span>
          <span className="swatch">
            <span className="swatch-box" style={{ background: "rgba(239,68,68,0.4)", borderColor: "#ef4444" }} />
            critical
          </span>
        </div>
      </div>

      <div>
        <div className="form-section-title">Medical (16)</div>
        <div className="grid-medical">
          {MEDICAL_SCHEMA_KEYS.map((key) => {
            const val = extraction.medical[key];
            const state = val ?? "unknown";
            const pulse = pulseSet.has(`medical.${key}`);
            return (
              <button
                key={key}
                type="button"
                aria-label={`${en.medicalShort[key]}: ${state}`}
                className={`field-box state-${state}${pulse ? " just-updated" : ""}`}
                onClick={() => toggleMedical(key)}
              >
                <span className="field-box-name">{en.medicalShort[key]}</span>
                <span className="field-box-state">{val ?? "—"}</span>
              </button>
            );
          })}
        </div>
      </div>

      <div>
        <div className="form-section-title">Hazards (8)</div>
        <div className="grid-eight">
          {HAZARD_SCHEMA_KEYS.map((key) => {
            const val = extraction.hazards[key];
            const state = val ?? "unknown";
            const pulse = pulseSet.has(`hazards.${key}`);
            return (
              <button
                key={key}
                type="button"
                aria-label={`${en.hazardsShort[key]}: ${state}`}
                className={`field-box state-${state}${pulse ? " just-updated" : ""}`}
                onClick={() => toggleHazard(key)}
              >
                <span className="field-box-name">{en.hazardsShort[key]}</span>
                <span className="field-box-state">{val ?? "—"}</span>
              </button>
            );
          })}
        </div>
      </div>

      <div>
        <div className="form-section-title">Needs (8)</div>
        <div className="grid-eight">
          {NEED_SCHEMA_KEYS.map((key) => {
            const val = extraction.needs[key];
            const state = val ?? "unknown";
            const pulse = pulseSet.has(`needs.${key}`);
            return (
              <button
                key={key}
                type="button"
                aria-label={`${en.needsShort[key]}: ${state}`}
                className={`field-box state-${state}${pulse ? " just-updated" : ""}`}
                onClick={() => toggleNeed(key)}
              >
                <span className="field-box-name">{en.needsShort[key]}</span>
                <span className="field-box-state">{val ?? "—"}</span>
              </button>
            );
          })}
        </div>
      </div>

      <div>
        <div className="form-section-title">Access, Household &amp; Urgency (7 · Urgency streams last)</div>
        <div className="grid-scalars">
          <button
            type="button"
            className={`field-box ${extraction.people !== null ? "state-scalar" : "state-unknown"}${pulseSet.has("people") ? " just-updated" : ""}`}
            onClick={cyclePeople}
          >
            <span className="field-box-name">People</span>
            <span className="field-box-state">
              {extraction.people === null ? "—" : extraction.people === 15 ? "15+" : String(extraction.people)}
            </span>
          </button>

          <button
            type="button"
            className={`field-box ${extraction.floor !== null ? "state-scalar" : "state-unknown"}${pulseSet.has("floor") ? " just-updated" : ""}`}
            onClick={cycleFloor}
          >
            <span className="field-box-name">Floor</span>
            <span className="field-box-state">
              {extraction.floor === null ? "—" : String(extraction.floor)}
            </span>
          </button>

          <button
            type="button"
            className={`field-box ${extraction.building_part !== "unknown" ? "state-scalar" : "state-unknown"}${pulseSet.has("building_part") ? " just-updated" : ""}`}
            onClick={cycleBuildingPart}
          >
            <span className="field-box-name">Wing</span>
            <span className="field-box-state">
              {extraction.building_part === "unknown" ? "—" : extraction.building_part}
            </span>
          </button>

          <button
            type="button"
            className={`field-box ${extraction.lift !== "unknown" ? (extraction.lift === "broken" ? "state-yes" : "state-scalar") : "state-unknown"}${pulseSet.has("lift") ? " just-updated" : ""}`}
            onClick={cycleLift}
          >
            <span className="field-box-name">Lift</span>
            <span className="field-box-state">
              {extraction.lift === "unknown" ? "—" : extraction.lift}
            </span>
          </button>

          <button
            type="button"
            className={`field-box ${extraction.mobility !== "unknown" ? (extraction.mobility === "trapped" ? "state-critical" : "state-yes") : "state-unknown"}${pulseSet.has("mobility") ? " just-updated" : ""}`}
            onClick={cycleMobility}
          >
            <span className="field-box-name">Mobility</span>
            <span className="field-box-state">
              {extraction.mobility === "unknown" ? "—" : extraction.mobility}
            </span>
          </button>

          <button
            type="button"
            className={`field-box ${extraction.didnt_fit ? "state-yes" : "state-unknown"}${pulseSet.has("didnt_fit") ? " just-updated" : ""}`}
            onClick={toggleDidntFit}
          >
            <span className="field-box-name">Follow-up</span>
            <span className="field-box-state">
              {extraction.didnt_fit ? "DIDNT_FIT" : "—"}
            </span>
          </button>

          <button
            type="button"
            className={`field-box urgency-cell ${urgencyClass}${pulseSet.has("urgency") ? " just-updated" : ""}`}
            onClick={cycleUrgency}
          >
            <span className="field-box-name">Urgency (last)</span>
            <span className="field-box-state">
              {urgencyVisible
                ? `${extraction.urgency} · ${en.urgency[extraction.urgency].title}`
                : "waiting..."}
            </span>
          </button>
        </div>
      </div>
    </section>
  );
}
