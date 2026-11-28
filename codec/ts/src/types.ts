export const PACKET_VERSION = 1 as const;
export const PACKET_BYTE_LENGTH = 23 as const;
export const PACKET_BIT_LENGTH = 184 as const;
export const EPOCH_UNIX_S = 1767225600 as const; // 2026-01-01T00:00:00Z
export const GPS_MAX_QUANT = 16777214 as const;
export const GPS_UNKNOWN = 0xffffff as const;
export const TIME_UNKNOWN = 0 as const;

export const MEDICAL_WIRE_KEYS = [
  "insulin",
  "dialysis",
  "oxygen",
  "powered_device",
  "cardiac",
  "breathing",
  "unconscious",
  "bleeding",
  "fracture",
  "burns",
  "hypothermia",
  "pregnancy",
  "infant",
  "elderly_frail",
  "medication_other",
  "mental_crisis",
] as const;

export const HAZARD_WIRE_KEYS = [
  "cold",
  "fire",
  "smoke_co",
  "gas",
  "water",
  "structural",
  "electrical",
  "violence",
] as const;

export const NEED_WIRE_KEYS = [
  "heat",
  "water",
  "food",
  "power",
  "medication",
  "evacuation",
  "transport",
  "information",
] as const;

export const MEDICAL_SCHEMA_KEYS = [...MEDICAL_WIRE_KEYS].sort() as readonly MedicalKey[];
export const HAZARD_SCHEMA_KEYS = [...HAZARD_WIRE_KEYS].sort() as readonly HazardKey[];
export const NEED_SCHEMA_KEYS = [...NEED_WIRE_KEYS].sort() as readonly NeedKey[];

export const MOBILITY_VALUES = [
  "unknown",
  "ok",
  "needs_help",
  "wheelchair",
  "bedbound",
  "trapped",
] as const;

export const BUILDING_PART_VALUES = [
  "unknown",
  "front",
  "rear",
  "side_wing",
  "courtyard",
  "other",
] as const;

export const LIFT_VALUES = ["unknown", "working", "broken", "none"] as const;

export const SENDER_LANG_VALUES = [
  "unknown",
  "de",
  "en",
  "uk",
  "tr",
  "ar",
  "other",
] as const;

export type MedicalKey = (typeof MEDICAL_WIRE_KEYS)[number];
export type HazardKey = (typeof HAZARD_WIRE_KEYS)[number];
export type NeedKey = (typeof NEED_WIRE_KEYS)[number];
export type Mobility = (typeof MOBILITY_VALUES)[number];
export type BuildingPart = (typeof BUILDING_PART_VALUES)[number];
export type Lift = (typeof LIFT_VALUES)[number];
export type SenderLang = (typeof SENDER_LANG_VALUES)[number];
export type Urgency = 0 | 1 | 2 | 3;

export type SparseLevel = "no" | "yes" | "critical";
export type FourStateLevel = "unknown" | SparseLevel;

export type SparseMap<K extends string> = Partial<Record<K, SparseLevel>>;

export interface ExtractionV1 {
  people: number | null; // null | 1..15 (15 means 15+)
  medical: SparseMap<MedicalKey>;
  hazards: SparseMap<HazardKey>;
  needs: SparseMap<NeedKey>;
  mobility: Mobility;
  floor: number | null; // null | -1..61
  building_part: BuildingPart;
  lift: Lift;
  didnt_fit: boolean;
  urgency: Urgency;
}

export interface PacketFlags {
  didnt_fit: boolean;
  sender_confirmed: boolean;
  ack_requested: boolean;
  low_confidence: boolean;
}

export interface PacketV1 {
  version: 1;
  flags: PacketFlags;
  timestamp_unix_s: number | null;
  lat: number | null;
  lon: number | null;
  urgency: Urgency;
  people: number | null; // null | 1..15
  medical: SparseMap<MedicalKey>;
  hazards: SparseMap<HazardKey>;
  needs: SparseMap<NeedKey>;
  mobility: Mobility;
  floor: number | null; // null | -1..61
  building_part: BuildingPart;
  lift: Lift;
  callback: boolean;
  sender_lang: SenderLang;
}

export type PacketErrorCode =
  | "INVALID_LENGTH"
  | "INVALID_PREFIX"
  | "INVALID_BASE32"
  | "INVALID_TRAILING_BIT"
  | "CRC_MISMATCH"
  | "UNSUPPORTED_VERSION"
  | "HALF_GPS_SENTINEL"
  | "INVALID_ENUM"
  | "OUT_OF_RANGE"
  | "INVALID_JSON"
  | "DUPLICATE_JSON_KEY"
  | "SCHEMA_VIOLATION";

export class PacketError extends Error {
  readonly code: PacketErrorCode;

  constructor(code: PacketErrorCode, message: string) {
    super(message);
    this.name = "PacketError";
    this.code = code;
  }
}

export function fieldToByteIndices(field: string): number[] {
  if (field === "didnt_fit" || field === "sender_confirmed" || field === "flags") return [0];
  if (field === "timestamp_unix_s" || field === "time_code") return [1, 2, 3];
  if (field === "lat") return [4, 5, 6];
  if (field === "lon") return [7, 8, 9];
  if (field === "urgency" || field === "people") return [10];
  if (field === "mobility") return [18, 19];
  if (field === "floor") return [19];
  if (field === "building_part") return [19, 20];
  if (field === "lift" || field === "callback" || field === "sender_lang") return [20];
  if (field === "crc16") return [21, 22];

  if (field.startsWith("medical.")) {
    const key = field.slice("medical.".length) as MedicalKey;
    const idx = MEDICAL_WIRE_KEYS.indexOf(key);
    if (idx >= 0) return [Math.floor((86 + 2 * idx) / 8)];
  }
  if (field.startsWith("hazards.")) {
    const key = field.slice("hazards.".length) as HazardKey;
    const idx = HAZARD_WIRE_KEYS.indexOf(key);
    if (idx >= 0) return [Math.floor((118 + 2 * idx) / 8)];
  }
  if (field.startsWith("needs.")) {
    const key = field.slice("needs.".length) as NeedKey;
    const idx = NEED_WIRE_KEYS.indexOf(key);
    if (idx >= 0) return [Math.floor((134 + 2 * idx) / 8)];
  }
  return [];
}
