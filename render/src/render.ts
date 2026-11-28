import {
  HAZARD_WIRE_KEYS,
  MEDICAL_WIRE_KEYS,
  NEED_WIRE_KEYS,
  fieldToByteIndices,
  triageScore,
  type PacketV1,
  type SparseLevel,
} from "@pigeon/codec";
import { TEMPLATES, type RenderLang } from "./templates.js";

export interface RenderedItem {
  field: string;
  key: string;
  section: "medical" | "hazards" | "needs";
  level: SparseLevel;
  text: string;
  shortLabel: string;
  byteIndices: number[];
}

export interface RenderedRescueCard {
  lang: RenderLang;
  dir: "ltr" | "rtl";
  urgency: PacketV1["urgency"];
  urgencyTitle: string;
  urgencySubtitle: string;
  triageScore: number;
  confirmed: boolean;
  didntFit: boolean;
  didntFitAlert: string | null;
  timestampText: string;
  gpsText: string;
  medicalActive: RenderedItem[];
  hazardsActive: RenderedItem[];
  needsActive: RenderedItem[];
  explicitNo: RenderedItem[];
  location: {
    people: string | null;
    floor: string | null;
    ukrainianFloorNote: string | null;
    buildingPart: string | null;
    lift: string | null;
    mobility: string | null;
  };
  flags: {
    callback: boolean;
    ackRequested: boolean;
    lowConfidence: boolean;
    senderLangLabel: string;
  };
  summaryLines: string[];
}

export interface ConfirmationChip {
  field: string;
  section: "medical" | "hazards" | "needs" | "location" | "urgency" | "flag";
  label: string;
  valueText: string;
  level: SparseLevel | "scalar" | "flag";
  byteIndices: number[];
}

export interface RenderedConfirmationCard {
  lang: RenderLang;
  dir: "ltr" | "rtl";
  confirmed: boolean;
  urgencyTitle: string;
  chips: ConfirmationChip[];
}

export function formatFloorText(
  floor: number | null,
  senderLang: PacketV1["sender_lang"],
  lang: RenderLang
): { floorText: string | null; note: string | null } {
  const t = TEMPLATES[lang];
  if (floor === null) return { floorText: null, note: null };
  const floorText =
    floor === -1
      ? t.ui.floorBasement
      : floor === 0
        ? t.ui.floorGround
        : t.ui.floorNumber(floor);
  const note = senderLang === "uk" && floor >= 1 ? t.ui.ukrainianFloorNote : null;
  return { floorText, note };
}

function sortBySeverity(items: RenderedItem[]): RenderedItem[] {
  const rank: Record<SparseLevel, number> = { critical: 0, yes: 1, no: 2 };
  return [...items].sort((a, b) => rank[a.level] - rank[b.level]);
}

export function renderRescueCard(packet: PacketV1, lang: RenderLang): RenderedRescueCard {
  const t = TEMPLATES[lang];

  const medicalActive: RenderedItem[] = [];
  const hazardsActive: RenderedItem[] = [];
  const needsActive: RenderedItem[] = [];
  const explicitNo: RenderedItem[] = [];

  for (const key of MEDICAL_WIRE_KEYS) {
    const level = packet.medical[key];
    if (!level) continue;
    const item: RenderedItem = {
      field: `medical.${key}`,
      key,
      section: "medical",
      level,
      text: t.medical[key][level],
      shortLabel: t.medicalShort[key],
      byteIndices: fieldToByteIndices(`medical.${key}`),
    };
    if (level === "no") explicitNo.push(item);
    else medicalActive.push(item);
  }

  for (const key of HAZARD_WIRE_KEYS) {
    const level = packet.hazards[key];
    if (!level) continue;
    const item: RenderedItem = {
      field: `hazards.${key}`,
      key,
      section: "hazards",
      level,
      text: t.hazards[key][level],
      shortLabel: t.hazardsShort[key],
      byteIndices: fieldToByteIndices(`hazards.${key}`),
    };
    if (level === "no") explicitNo.push(item);
    else hazardsActive.push(item);
  }

  for (const key of NEED_WIRE_KEYS) {
    const level = packet.needs[key];
    if (!level) continue;
    const item: RenderedItem = {
      field: `needs.${key}`,
      key,
      section: "needs",
      level,
      text: t.needs[key][level],
      shortLabel: t.needsShort[key],
      byteIndices: fieldToByteIndices(`needs.${key}`),
    };
    if (level === "no") explicitNo.push(item);
    else needsActive.push(item);
  }

  const { floorText, note } = formatFloorText(packet.floor, packet.sender_lang, lang);

  const timestampText =
    packet.timestamp_unix_s === null
      ? t.ui.noTime
      : new Date(packet.timestamp_unix_s * 1000).toISOString().slice(0, 16).replace("T", " ") + " UTC";

  const gpsText =
    packet.lat === null || packet.lon === null
      ? t.ui.noGps
      : `${packet.lat.toFixed(5)}, ${packet.lon.toFixed(5)}`;

  const sortedMed = sortBySeverity(medicalActive);
  const sortedHaz = sortBySeverity(hazardsActive);
  const sortedNeeds = sortBySeverity(needsActive);

  const summaryLines: string[] = [];
  summaryLines.push(`${t.ui.urgencyPrefix} ${packet.urgency}: ${t.urgency[packet.urgency].title}`);
  for (const item of sortedMed) summaryLines.push(item.text);
  for (const item of sortedHaz) summaryLines.push(item.text);
  for (const item of sortedNeeds) summaryLines.push(item.text);
  if (packet.people !== null) summaryLines.push(t.ui.peopleFormat(packet.people));
  if (floorText !== null) {
    summaryLines.push(note ? `${floorText} ${note}` : floorText);
  }
  if (packet.building_part !== "unknown") summaryLines.push(t.buildingPart[packet.building_part]);
  if (packet.lift !== "unknown") summaryLines.push(`${t.ui.liftLabel}: ${t.lift[packet.lift]}`);
  if (packet.mobility !== "unknown") summaryLines.push(t.mobility[packet.mobility]);
  if (packet.flags.didnt_fit) summaryLines.push(t.ui.didntFitAlert);

  return {
    lang,
    dir: t.dir,
    urgency: packet.urgency,
    urgencyTitle: t.urgency[packet.urgency].title,
    urgencySubtitle: t.urgency[packet.urgency].subtitle,
    triageScore: triageScore(packet),
    confirmed: packet.flags.sender_confirmed,
    didntFit: packet.flags.didnt_fit,
    didntFitAlert: packet.flags.didnt_fit ? t.ui.didntFitAlert : null,
    timestampText,
    gpsText,
    medicalActive: sortedMed,
    hazardsActive: sortedHaz,
    needsActive: sortedNeeds,
    explicitNo,
    location: {
      people: packet.people !== null ? t.ui.peopleFormat(packet.people) : null,
      floor: floorText,
      ukrainianFloorNote: note,
      buildingPart: packet.building_part !== "unknown" ? t.buildingPart[packet.building_part] : null,
      lift: packet.lift !== "unknown" ? t.lift[packet.lift] : null,
      mobility: packet.mobility !== "unknown" ? t.mobility[packet.mobility] : null,
    },
    flags: {
      callback: packet.callback,
      ackRequested: packet.flags.ack_requested,
      lowConfidence: packet.flags.low_confidence,
      senderLangLabel: t.senderLangNames[packet.sender_lang],
    },
    summaryLines,
  };
}

export function renderConfirmationCard(
  packet: PacketV1,
  lang: RenderLang
): RenderedConfirmationCard {
  const t = TEMPLATES[lang];
  const chips: ConfirmationChip[] = [];

  chips.push({
    field: "urgency",
    section: "urgency",
    label: `${t.ui.urgencyPrefix} ${packet.urgency}`,
    valueText: t.urgency[packet.urgency].title,
    level: packet.urgency === 3 ? "critical" : packet.urgency >= 1 ? "yes" : "no",
    byteIndices: fieldToByteIndices("urgency"),
  });

  for (const key of MEDICAL_WIRE_KEYS) {
    const level = packet.medical[key];
    if (!level) continue;
    chips.push({
      field: `medical.${key}`,
      section: "medical",
      label: t.medicalShort[key],
      valueText: t.medical[key][level],
      level,
      byteIndices: fieldToByteIndices(`medical.${key}`),
    });
  }

  for (const key of HAZARD_WIRE_KEYS) {
    const level = packet.hazards[key];
    if (!level) continue;
    chips.push({
      field: `hazards.${key}`,
      section: "hazards",
      label: t.hazardsShort[key],
      valueText: t.hazards[key][level],
      level,
      byteIndices: fieldToByteIndices(`hazards.${key}`),
    });
  }

  for (const key of NEED_WIRE_KEYS) {
    const level = packet.needs[key];
    if (!level) continue;
    chips.push({
      field: `needs.${key}`,
      section: "needs",
      label: t.needsShort[key],
      valueText: t.needs[key][level],
      level,
      byteIndices: fieldToByteIndices(`needs.${key}`),
    });
  }

  if (packet.people !== null) {
    chips.push({
      field: "people",
      section: "location",
      label: t.ui.peopleLabel,
      valueText: t.ui.peopleFormat(packet.people),
      level: "scalar",
      byteIndices: fieldToByteIndices("people"),
    });
  }

  const { floorText, note } = formatFloorText(packet.floor, packet.sender_lang, lang);
  if (floorText !== null) {
    chips.push({
      field: "floor",
      section: "location",
      label: t.ui.floorLabel,
      valueText: note ? `${floorText} ${note}` : floorText,
      level: "scalar",
      byteIndices: fieldToByteIndices("floor"),
    });
  }

  if (packet.building_part !== "unknown") {
    chips.push({
      field: "building_part",
      section: "location",
      label: t.ui.buildingPartLabel,
      valueText: t.buildingPart[packet.building_part],
      level: "scalar",
      byteIndices: fieldToByteIndices("building_part"),
    });
  }

  if (packet.lift !== "unknown") {
    chips.push({
      field: "lift",
      section: "location",
      label: t.ui.liftLabel,
      valueText: t.lift[packet.lift],
      level: "scalar",
      byteIndices: fieldToByteIndices("lift"),
    });
  }

  if (packet.mobility !== "unknown") {
    chips.push({
      field: "mobility",
      section: "location",
      label: t.ui.mobilityLabel,
      valueText: t.mobility[packet.mobility],
      level: "scalar",
      byteIndices: fieldToByteIndices("mobility"),
    });
  }

  if (packet.flags.didnt_fit) {
    chips.push({
      field: "didnt_fit",
      section: "flag",
      label: "didnt_fit",
      valueText: t.ui.didntFitAlert,
      level: "flag",
      byteIndices: fieldToByteIndices("didnt_fit"),
    });
  }

  return {
    lang,
    dir: t.dir,
    confirmed: packet.flags.sender_confirmed,
    urgencyTitle: t.urgency[packet.urgency].title,
    chips,
  };
}
