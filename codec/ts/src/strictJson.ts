import {
  BUILDING_PART_VALUES,
  HAZARD_SCHEMA_KEYS,
  LIFT_VALUES,
  MEDICAL_SCHEMA_KEYS,
  MOBILITY_VALUES,
  NEED_SCHEMA_KEYS,
  PacketError,
  type BuildingPart,
  type ExtractionV1,
  type Lift,
  type Mobility,
  type SparseLevel,
  type Urgency,
} from "./types.js";

const REQUIRED_ROOT_KEYS = [
  "people",
  "medical",
  "hazards",
  "needs",
  "mobility",
  "floor",
  "building_part",
  "lift",
  "didnt_fit",
  "urgency",
] as const;

const SPARSE_LEVEL_SET = new Set<string>(["no", "yes", "critical"]);
const MEDICAL_KEY_SET = new Set<string>(MEDICAL_SCHEMA_KEYS);
const HAZARD_KEY_SET = new Set<string>(HAZARD_SCHEMA_KEYS);
const NEED_KEY_SET = new Set<string>(NEED_SCHEMA_KEYS);
const MOBILITY_SET = new Set<string>(MOBILITY_VALUES);
const BUILDING_PART_SET = new Set<string>(BUILDING_PART_VALUES);
const LIFT_SET = new Set<string>(LIFT_VALUES);

/**
 * Strict RFC 8259 JSON parser that rejects duplicate object keys at ANY depth.
 */
export function parseStrictJson(input: string): unknown {
  let pos = 0;
  const len = input.length;

  function skipWs(): void {
    while (pos < len) {
      const c = input.charCodeAt(pos);
      if (c === 0x20 || c === 0x09 || c === 0x0a || c === 0x0d) {
        pos++;
      } else {
        break;
      }
    }
  }

  function parseString(): string {
    if (input[pos] !== '"') {
      throw new PacketError("INVALID_JSON", `Expected '"' at position ${pos}`);
    }
    const start = pos;
    pos++;
    while (pos < len) {
      const ch = input[pos]!;
      if (ch === '"') {
        pos++;
        try {
          return JSON.parse(input.slice(start, pos)) as string;
        } catch (err) {
          throw new PacketError(
            "INVALID_JSON",
            `Invalid string escape at ${start}: ${String(err)}`
          );
        }
      }
      if (ch === "\\") {
        pos += 2;
        continue;
      }
      if (ch.charCodeAt(0) < 0x20) {
        throw new PacketError("INVALID_JSON", `Unescaped control character at ${pos}`);
      }
      pos++;
    }
    throw new PacketError("INVALID_JSON", `Unterminated string starting at ${start}`);
  }

  function parseObject(): Record<string, unknown> {
    pos++; // skip '{'
    skipWs();
    const obj: Record<string, unknown> = Object.create(null) as Record<string, unknown>;
    const seen = new Set<string>();
    if (input[pos] === "}") {
      pos++;
      return obj;
    }
    while (pos < len) {
      skipWs();
      if (input[pos] !== '"') {
        throw new PacketError("INVALID_JSON", `Expected string key at ${pos}`);
      }
      const key = parseString();
      if (seen.has(key)) {
        throw new PacketError(
          "DUPLICATE_JSON_KEY",
          `Duplicate JSON key "${key}" rejected`
        );
      }
      seen.add(key);
      skipWs();
      if (input[pos] !== ":") {
        throw new PacketError("INVALID_JSON", `Expected ':' after key "${key}" at ${pos}`);
      }
      pos++;
      skipWs();
      obj[key] = parseValue();
      skipWs();
      if (input[pos] === ",") {
        pos++;
        continue;
      }
      if (input[pos] === "}") {
        pos++;
        return obj;
      }
      throw new PacketError("INVALID_JSON", `Expected ',' or '}' at ${pos}`);
    }
    throw new PacketError("INVALID_JSON", "Unterminated object");
  }

  function parseArray(): unknown[] {
    pos++; // skip '['
    skipWs();
    const arr: unknown[] = [];
    if (input[pos] === "]") {
      pos++;
      return arr;
    }
    while (pos < len) {
      skipWs();
      arr.push(parseValue());
      skipWs();
      if (input[pos] === ",") {
        pos++;
        continue;
      }
      if (input[pos] === "]") {
        pos++;
        return arr;
      }
      throw new PacketError("INVALID_JSON", `Expected ',' or ']' at ${pos}`);
    }
    throw new PacketError("INVALID_JSON", "Unterminated array");
  }

  function parseLiteral(literal: string, value: unknown): unknown {
    if (input.slice(pos, pos + literal.length) !== literal) {
      throw new PacketError("INVALID_JSON", `Unexpected token at ${pos}`);
    }
    pos += literal.length;
    return value;
  }

  function parseNumber(): number {
    const match = /^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/.exec(input.slice(pos));
    if (!match) {
      throw new PacketError("INVALID_JSON", `Invalid number at ${pos}`);
    }
    pos += match[0].length;
    const n = Number(match[0]);
    if (!Number.isFinite(n)) {
      throw new PacketError("INVALID_JSON", `Non-finite number: ${match[0]}`);
    }
    return n;
  }

  function parseValue(): unknown {
    skipWs();
    if (pos >= len) {
      throw new PacketError("INVALID_JSON", "Unexpected end of JSON input");
    }
    const ch = input[pos]!;
    if (ch === "{") return parseObject();
    if (ch === "[") return parseArray();
    if (ch === '"') return parseString();
    if (ch === "t") return parseLiteral("true", true);
    if (ch === "f") return parseLiteral("false", false);
    if (ch === "n") return parseLiteral("null", null);
    if (ch === "-" || (ch >= "0" && ch <= "9")) return parseNumber();
    throw new PacketError("INVALID_JSON", `Unexpected character '${ch}' at ${pos}`);
  }

  const result = parseValue();
  skipWs();
  if (pos !== len) {
    throw new PacketError("INVALID_JSON", `Trailing characters at position ${pos}`);
  }
  return result;
}

function validateSparseMap<K extends string>(
  raw: unknown,
  allowedKeys: Set<string>,
  mapName: string
): Partial<Record<K, SparseLevel>> {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) {
    throw new PacketError("SCHEMA_VIOLATION", `"${mapName}" must be an object`);
  }
  const obj = raw as Record<string, unknown>;
  const out: Partial<Record<K, SparseLevel>> = {};
  for (const [k, v] of Object.entries(obj)) {
    if (!allowedKeys.has(k)) {
      throw new PacketError(
        "SCHEMA_VIOLATION",
        `Unknown key "${k}" in "${mapName}"`
      );
    }
    if (typeof v !== "string" || !SPARSE_LEVEL_SET.has(v)) {
      throw new PacketError(
        "SCHEMA_VIOLATION",
        `Invalid value "${String(v)}" for "${mapName}.${k}" (must be "no" | "yes" | "critical")`
      );
    }
    out[k as K] = v as SparseLevel;
  }
  return out;
}

export function validateExtractionV1(raw: unknown): ExtractionV1 {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) {
    throw new PacketError("SCHEMA_VIOLATION", "Root extraction must be a JSON object");
  }
  const obj = raw as Record<string, unknown>;
  const keys = Object.keys(obj);
  const allowed = new Set<string>(REQUIRED_ROOT_KEYS);

  for (const k of keys) {
    if (!allowed.has(k)) {
      throw new PacketError("SCHEMA_VIOLATION", `Unexpected root key "${k}"`);
    }
  }
  for (const req of REQUIRED_ROOT_KEYS) {
    if (!(req in obj)) {
      throw new PacketError("SCHEMA_VIOLATION", `Missing required root key "${req}"`);
    }
  }

  const people = obj.people;
  if (
    people !== null &&
    (typeof people !== "number" || !Number.isInteger(people) || people < 1 || people > 15)
  ) {
    throw new PacketError("SCHEMA_VIOLATION", `"people" must be null or integer 1..15`);
  }

  const medical = validateSparseMap(obj.medical, MEDICAL_KEY_SET, "medical");
  const hazards = validateSparseMap(obj.hazards, HAZARD_KEY_SET, "hazards");
  const needs = validateSparseMap(obj.needs, NEED_KEY_SET, "needs");

  if (typeof obj.mobility !== "string" || !MOBILITY_SET.has(obj.mobility)) {
    throw new PacketError("SCHEMA_VIOLATION", `Invalid "mobility": ${String(obj.mobility)}`);
  }

  const floor = obj.floor;
  if (
    floor !== null &&
    (typeof floor !== "number" || !Number.isInteger(floor) || floor < -1 || floor > 61)
  ) {
    throw new PacketError("SCHEMA_VIOLATION", `"floor" must be null or integer -1..61`);
  }

  if (
    typeof obj.building_part !== "string" ||
    !BUILDING_PART_SET.has(obj.building_part)
  ) {
    throw new PacketError(
      "SCHEMA_VIOLATION",
      `Invalid "building_part": ${String(obj.building_part)}`
    );
  }

  if (typeof obj.lift !== "string" || !LIFT_SET.has(obj.lift)) {
    throw new PacketError("SCHEMA_VIOLATION", `Invalid "lift": ${String(obj.lift)}`);
  }

  if (typeof obj.didnt_fit !== "boolean") {
    throw new PacketError("SCHEMA_VIOLATION", `"didnt_fit" must be boolean`);
  }

  if (
    typeof obj.urgency !== "number" ||
    !Number.isInteger(obj.urgency) ||
    obj.urgency < 0 ||
    obj.urgency > 3
  ) {
    throw new PacketError("SCHEMA_VIOLATION", `"urgency" must be integer 0..3`);
  }

  return {
    people: people as number | null,
    medical,
    hazards,
    needs,
    mobility: obj.mobility as Mobility,
    floor: floor as number | null,
    building_part: obj.building_part as BuildingPart,
    lift: obj.lift as Lift,
    didnt_fit: obj.didnt_fit,
    urgency: obj.urgency as Urgency,
  };
}

export function parseAndValidateExtraction(jsonText: string): ExtractionV1 {
  const parsed = parseStrictJson(jsonText);
  return validateExtractionV1(parsed);
}
