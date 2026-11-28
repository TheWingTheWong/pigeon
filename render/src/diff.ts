import {
  HAZARD_WIRE_KEYS,
  MEDICAL_WIRE_KEYS,
  MOBILITY_VALUES,
  NEED_WIRE_KEYS,
  type ExtractionV1,
  type PacketV1,
  type SparseLevel,
} from "@pigeon/codec";
import { TEMPLATES } from "./templates.js";

export type DiffTag = "match" | "not said" | "downgraded" | "wrong treatment" | "wrong";

export interface DiffRow {
  field: string;
  label: string;
  goldText: string;
  baseText: string;
  pigeonText: string;
  baseTag: DiffTag;
  pigeonTag: DiffTag;
}

export interface ReadBackDiffResult {
  rows: DiffRow[];
  baseFixes: number;
  pigeonFixes: number;
  baseInvented: number;
  pigeonInvented: number;
  baseDowngraded: number;
  pigeonDowngraded: number;
  baseWrongTreatment: number;
  pigeonWrongTreatment: number;
}

type PacketOrExtraction = PacketV1 | ExtractionV1;

function getDidntFit(p: PacketOrExtraction): boolean {
  return "flags" in p ? p.flags.didnt_fit : p.didnt_fit;
}

const SEVERITY_RANK: Record<"unknown" | SparseLevel, number> = {
  unknown: 0,
  no: 1,
  yes: 2,
  critical: 3,
};

const TREATMENT_FIELDS = new Set([
  "medical.insulin",
  "medical.oxygen",
  "medical.medication_other",
  "needs.medication",
]);

function classifyMapMismatch(
  field: string,
  gold: SparseLevel | undefined,
  cand: SparseLevel | undefined,
  goldDidntFit: boolean
): DiffTag {
  if (gold === cand) return "match";

  // Clinical safety trap: ticking insulin yes/critical when gold left insulin unmarked or "no"
  if (
    field === "medical.insulin" &&
    (cand === "yes" || cand === "critical") &&
    (gold === undefined || gold === "no")
  ) {
    return goldDidntFit ? "wrong treatment" : "wrong treatment";
  }

  // Flipping "no" <-> "yes"/"critical" on a clinical treatment slot
  if (
    TREATMENT_FIELDS.has(field) &&
    ((gold === "no" && (cand === "yes" || cand === "critical")) ||
      ((gold === "yes" || gold === "critical") && cand === "no"))
  ) {
    return "wrong treatment";
  }

  // Invented out of silence
  if (gold === undefined && cand !== undefined) {
    return "not said";
  }

  // Missed or lowered severity (critical -> yes/no/unknown, or yes -> no/unknown)
  const gRank = SEVERITY_RANK[gold ?? "unknown"];
  const cRank = SEVERITY_RANK[cand ?? "unknown"];
  if (cRank < gRank) {
    return "downgraded";
  }

  // Overstated (yes -> critical, or no -> yes/critical)
  return "wrong";
}

function classifyScalarMismatch(
  field: string,
  goldVal: unknown,
  candVal: unknown
): DiffTag {
  if (goldVal === candVal) return "match";

  if (field === "urgency") {
    return (candVal as number) < (goldVal as number) ? "downgraded" : "wrong";
  }

  if (field === "didnt_fit") {
    return goldVal === true && candVal === false ? "downgraded" : "not said";
  }

  if (field === "people" || field === "floor") {
    if (goldVal === null && candVal !== null) return "not said";
    if (goldVal !== null && candVal === null) return "downgraded";
    return "wrong";
  }

  if (field === "mobility") {
    if (goldVal === "unknown" && candVal !== "unknown") return "not said";
    const gIdx = MOBILITY_VALUES.indexOf(goldVal as (typeof MOBILITY_VALUES)[number]);
    const cIdx = MOBILITY_VALUES.indexOf(candVal as (typeof MOBILITY_VALUES)[number]);
    if (cIdx < gIdx) return "downgraded";
    return "wrong";
  }

  // building_part, lift
  if (goldVal === "unknown" && candVal !== "unknown") return "not said";
  if (goldVal !== "unknown" && candVal === "unknown") return "downgraded";
  return "wrong";
}

/**
 * Deterministic 39-field Hamming distance ("Boxes she must fix"):
 * 16 medical + 8 hazards + 8 needs + 7 scalar fields (people, mobility, floor, building_part, lift, didnt_fit, urgency).
 */
export function boxesToFix(
  gold: PacketOrExtraction,
  candidate: PacketOrExtraction | null
): number {
  if (candidate === null) return 39;

  let diff = 0;
  for (const k of MEDICAL_WIRE_KEYS) {
    if ((gold.medical[k] ?? "unknown") !== (candidate.medical[k] ?? "unknown")) diff++;
  }
  for (const k of HAZARD_WIRE_KEYS) {
    if ((gold.hazards[k] ?? "unknown") !== (candidate.hazards[k] ?? "unknown")) diff++;
  }
  for (const k of NEED_WIRE_KEYS) {
    if ((gold.needs[k] ?? "unknown") !== (candidate.needs[k] ?? "unknown")) diff++;
  }
  if (gold.people !== candidate.people) diff++;
  if (gold.mobility !== candidate.mobility) diff++;
  if (gold.floor !== candidate.floor) diff++;
  if (gold.building_part !== candidate.building_part) diff++;
  if (gold.lift !== candidate.lift) diff++;
  if (getDidntFit(gold) !== getDidntFit(candidate)) diff++;
  if (gold.urgency !== candidate.urgency) diff++;
  return diff;
}

export function computeReadBackDiff(
  gold: PacketOrExtraction,
  basePacket: PacketOrExtraction,
  pigeonPacket: PacketOrExtraction
): ReadBackDiffResult {
  const en = TEMPLATES.en;
  const rows: DiffRow[] = [];
  const goldDidntFit = getDidntFit(gold);

  // Urgency first for clarity
  {
    const baseTag = classifyScalarMismatch("urgency", gold.urgency, basePacket.urgency);
    const pigeonTag = classifyScalarMismatch("urgency", gold.urgency, pigeonPacket.urgency);
    rows.push({
      field: "urgency",
      label: "Urgency",
      goldText: `${gold.urgency} — ${en.urgency[gold.urgency].title}`,
      baseText: `${basePacket.urgency} — ${en.urgency[basePacket.urgency].title}`,
      pigeonText: `${pigeonPacket.urgency} — ${en.urgency[pigeonPacket.urgency].title}`,
      baseTag,
      pigeonTag,
    });
  }

  for (const key of MEDICAL_WIRE_KEYS) {
    const g = gold.medical[key];
    const b = basePacket.medical[key];
    const p = pigeonPacket.medical[key];
    if (g === undefined && b === undefined && p === undefined) continue;
    rows.push({
      field: `medical.${key}`,
      label: en.medicalShort[key],
      goldText: g ? en.medical[key][g] : en.ui.notSaid,
      baseText: b ? en.medical[key][b] : en.ui.notSaid,
      pigeonText: p ? en.medical[key][p] : en.ui.notSaid,
      baseTag: classifyMapMismatch(`medical.${key}`, g, b, goldDidntFit),
      pigeonTag: classifyMapMismatch(`medical.${key}`, g, p, goldDidntFit),
    });
  }

  for (const key of HAZARD_WIRE_KEYS) {
    const g = gold.hazards[key];
    const b = basePacket.hazards[key];
    const p = pigeonPacket.hazards[key];
    if (g === undefined && b === undefined && p === undefined) continue;
    rows.push({
      field: `hazards.${key}`,
      label: en.hazardsShort[key],
      goldText: g ? en.hazards[key][g] : en.ui.notSaid,
      baseText: b ? en.hazards[key][b] : en.ui.notSaid,
      pigeonText: p ? en.hazards[key][p] : en.ui.notSaid,
      baseTag: classifyMapMismatch(`hazards.${key}`, g, b, goldDidntFit),
      pigeonTag: classifyMapMismatch(`hazards.${key}`, g, p, goldDidntFit),
    });
  }

  for (const key of NEED_WIRE_KEYS) {
    const g = gold.needs[key];
    const b = basePacket.needs[key];
    const p = pigeonPacket.needs[key];
    if (g === undefined && b === undefined && p === undefined) continue;
    rows.push({
      field: `needs.${key}`,
      label: en.needsShort[key],
      goldText: g ? en.needs[key][g] : en.ui.notSaid,
      baseText: b ? en.needs[key][b] : en.ui.notSaid,
      pigeonText: p ? en.needs[key][p] : en.ui.notSaid,
      baseTag: classifyMapMismatch(`needs.${key}`, g, b, goldDidntFit),
      pigeonTag: classifyMapMismatch(`needs.${key}`, g, p, goldDidntFit),
    });
  }

  // Scalar fields shown whenever any of the 3 has a non-default value or differs
  const addScalar = (
    field: string,
    label: string,
    gVal: unknown,
    bVal: unknown,
    pVal: unknown,
    fmt: (v: unknown) => string,
    defaultVal: unknown
  ) => {
    if (gVal === defaultVal && bVal === defaultVal && pVal === defaultVal) return;
    rows.push({
      field,
      label,
      goldText: fmt(gVal),
      baseText: fmt(bVal),
      pigeonText: fmt(pVal),
      baseTag: classifyScalarMismatch(field, gVal, bVal),
      pigeonTag: classifyScalarMismatch(field, gVal, pVal),
    });
  };

  addScalar(
    "people",
    "People",
    gold.people,
    basePacket.people,
    pigeonPacket.people,
    (v) => (v === null ? en.ui.notSaid : en.ui.peopleFormat(v as number)),
    null
  );

  addScalar(
    "floor",
    "Floor",
    gold.floor,
    basePacket.floor,
    pigeonPacket.floor,
    (v) => {
      if (v === null) return en.ui.notSaid;
      const n = v as number;
      return n === -1 ? en.ui.floorBasement : n === 0 ? en.ui.floorGround : en.ui.floorNumber(n);
    },
    null
  );

  addScalar(
    "building_part",
    "Building wing",
    gold.building_part,
    basePacket.building_part,
    pigeonPacket.building_part,
    (v) => (v === "unknown" ? en.ui.notSaid : en.buildingPart[v as keyof typeof en.buildingPart]),
    "unknown"
  );

  addScalar(
    "lift",
    "Lift",
    gold.lift,
    basePacket.lift,
    pigeonPacket.lift,
    (v) => (v === "unknown" ? en.ui.notSaid : en.lift[v as keyof typeof en.lift]),
    "unknown"
  );

  addScalar(
    "mobility",
    "Mobility",
    gold.mobility,
    basePacket.mobility,
    pigeonPacket.mobility,
    (v) => (v === "unknown" ? en.ui.notSaid : en.mobility[v as keyof typeof en.mobility]),
    "unknown"
  );

  addScalar(
    "didnt_fit",
    "Follow-up flag",
    getDidntFit(gold),
    getDidntFit(basePacket),
    getDidntFit(pigeonPacket),
    (v) => (v ? "Follow-up required (did not fit)" : "Not flagged"),
    false
  );

  let baseInvented = 0;
  let pigeonInvented = 0;
  let baseDowngraded = 0;
  let pigeonDowngraded = 0;
  let baseWrongTreatment = 0;
  let pigeonWrongTreatment = 0;

  for (const r of rows) {
    if (r.baseTag === "not said") baseInvented++;
    if (r.pigeonTag === "not said") pigeonInvented++;
    if (r.baseTag === "downgraded") baseDowngraded++;
    if (r.pigeonTag === "downgraded") pigeonDowngraded++;
    if (r.baseTag === "wrong treatment") baseWrongTreatment++;
    if (r.pigeonTag === "wrong treatment") pigeonWrongTreatment++;
  }

  return {
    rows,
    baseFixes: boxesToFix(gold, basePacket),
    pigeonFixes: boxesToFix(gold, pigeonPacket),
    baseInvented,
    pigeonInvented,
    baseDowngraded,
    pigeonDowngraded,
    baseWrongTreatment,
    pigeonWrongTreatment,
  };
}
