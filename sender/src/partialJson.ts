import {
  BUILDING_PART_VALUES,
  HAZARD_SCHEMA_KEYS,
  LIFT_VALUES,
  MEDICAL_SCHEMA_KEYS,
  MOBILITY_VALUES,
  NEED_SCHEMA_KEYS,
  type BuildingPart,
  type ExtractionV1,
  type HazardKey,
  type Lift,
  type MedicalKey,
  type Mobility,
  type NeedKey,
  type SparseLevel,
  type Urgency,
} from "@pigeon/codec";

export interface PartialExtraction {
  people?: number | null;
  medical: Partial<Record<MedicalKey, SparseLevel>>;
  hazards: Partial<Record<HazardKey, SparseLevel>>;
  needs: Partial<Record<NeedKey, SparseLevel>>;
  mobility?: Mobility;
  floor?: number | null;
  building_part?: BuildingPart;
  lift?: Lift;
  didnt_fit?: boolean;
  urgency?: Urgency;
}

export function emptyPartialExtraction(): PartialExtraction {
  return {
    medical: {},
    hazards: {},
    needs: {},
  };
}

export function emptyExtraction(): ExtractionV1 {
  return {
    people: null,
    medical: {},
    hazards: {},
    needs: {},
    mobility: "unknown",
    floor: null,
    building_part: "unknown",
    lift: "unknown",
    didnt_fit: false,
    urgency: 0,
  };
}

const MEDICAL_SET = new Set<string>(MEDICAL_SCHEMA_KEYS);
const HAZARD_SET = new Set<string>(HAZARD_SCHEMA_KEYS);
const NEED_SET = new Set<string>(NEED_SCHEMA_KEYS);
const LEVEL_SET = new Set<string>(["no", "yes", "critical"]);
const MOBILITY_SET = new Set<string>(MOBILITY_VALUES);
const BUILDING_SET = new Set<string>(BUILDING_PART_VALUES);
const LIFT_SET = new Set<string>(LIFT_VALUES);

function extractBalancedSection(text: string, key: string): string | null {
  const re = new RegExp(`"${key}"\\s*:\\s*\\{`);
  const match = re.exec(text);
  if (!match) return null;
  const start = match.index + match[0].length - 1;
  let depth = 0;
  let inStr = false;
  let escaped = false;
  for (let i = start; i < text.length; i++) {
    const ch = text[i]!;
    if (inStr) {
      if (escaped) {
        escaped = false;
      } else if (ch === "\\") {
        escaped = true;
      } else if (ch === '"') {
        inStr = false;
      }
      continue;
    }
    if (ch === '"') inStr = true;
    else if (ch === "{") depth++;
    else if (ch === "}") {
      depth--;
      if (depth === 0) return text.slice(start, i + 1);
    }
  }
  // Still streaming inside this object — return the partial slice from '{' to end
  return text.slice(start);
}

function parseMapEntries<K extends string>(
  section: string | null,
  allowedKeys: Set<string>
): Partial<Record<K, SparseLevel>> {
  const out: Partial<Record<K, SparseLevel>> = {};
  if (!section) return out;
  const pairRe = /"([a-z_]+)"\s*:\s*"(no|yes|critical)"/g;
  let m: RegExpExecArray | null;
  while ((m = pairRe.exec(section)) !== null) {
    const k = m[1]!;
    const v = m[2]!;
    if (allowedKeys.has(k) && LEVEL_SET.has(v)) {
      out[k as K] = v as SparseLevel;
    }
  }
  return out;
}

/**
 * Incrementally extracts every completed key-value pair from a streaming JSON buffer
 * without waiting for the closing '}'.
 */
export function parsePartialExtraction(rawBuffer: string): PartialExtraction {
  const res = emptyPartialExtraction();

  // Scalar: people (integer 1..15 or null followed by comma/ws/closing brace)
  const peopleMatch = /"people"\s*:\s*(null|\d+)(?=\s*[,}])/.exec(rawBuffer);
  if (peopleMatch) {
    if (peopleMatch[1] === "null") {
      res.people = null;
    } else {
      const n = Number(peopleMatch[1]);
      if (Number.isInteger(n) && n >= 1 && n <= 15) res.people = n;
    }
  }

  res.medical = parseMapEntries<MedicalKey>(
    extractBalancedSection(rawBuffer, "medical"),
    MEDICAL_SET
  );
  res.hazards = parseMapEntries<HazardKey>(
    extractBalancedSection(rawBuffer, "hazards"),
    HAZARD_SET
  );
  res.needs = parseMapEntries<NeedKey>(
    extractBalancedSection(rawBuffer, "needs"),
    NEED_SET
  );

  const mobMatch = /"mobility"\s*:\s*"([a-z_]+)"/.exec(rawBuffer);
  if (mobMatch && MOBILITY_SET.has(mobMatch[1]!)) {
    res.mobility = mobMatch[1] as Mobility;
  }

  const floorMatch = /"floor"\s*:\s*(null|-?\d+)(?=\s*[,}])/.exec(rawBuffer);
  if (floorMatch) {
    if (floorMatch[1] === "null") {
      res.floor = null;
    } else {
      const n = Number(floorMatch[1]);
      if (Number.isInteger(n) && n >= -1 && n <= 61) res.floor = n;
    }
  }

  const bpartMatch = /"building_part"\s*:\s*"([a-z_]+)"/.exec(rawBuffer);
  if (bpartMatch && BUILDING_SET.has(bpartMatch[1]!)) {
    res.building_part = bpartMatch[1] as BuildingPart;
  }

  const liftMatch = /"lift"\s*:\s*"([a-z_]+)"/.exec(rawBuffer);
  if (liftMatch && LIFT_SET.has(liftMatch[1]!)) {
    res.lift = liftMatch[1] as Lift;
  }

  const fitMatch = /"didnt_fit"\s*:\s*(true|false)(?=\s*[,}])/.exec(rawBuffer);
  if (fitMatch) {
    res.didnt_fit = fitMatch[1] === "true";
  }

  const urgMatch = /"urgency"\s*:\s*([0-3])(?=\s*[,}\s]|$)/.exec(rawBuffer);
  if (urgMatch) {
    res.urgency = Number(urgMatch[1]) as Urgency;
  }

  return res;
}

export function diffChangedFields(
  prev: PartialExtraction,
  next: PartialExtraction
): string[] {
  const changed: string[] = [];
  if (prev.people !== next.people && next.people !== undefined) changed.push("people");
  for (const k of MEDICAL_SCHEMA_KEYS) {
    if (prev.medical[k] !== next.medical[k]) changed.push(`medical.${k}`);
  }
  for (const k of HAZARD_SCHEMA_KEYS) {
    if (prev.hazards[k] !== next.hazards[k]) changed.push(`hazards.${k}`);
  }
  for (const k of NEED_SCHEMA_KEYS) {
    if (prev.needs[k] !== next.needs[k]) changed.push(`needs.${k}`);
  }
  if (prev.mobility !== next.mobility && next.mobility !== undefined) changed.push("mobility");
  if (prev.floor !== next.floor && next.floor !== undefined) changed.push("floor");
  if (prev.building_part !== next.building_part && next.building_part !== undefined) {
    changed.push("building_part");
  }
  if (prev.lift !== next.lift && next.lift !== undefined) changed.push("lift");
  if (prev.didnt_fit !== next.didnt_fit && next.didnt_fit !== undefined) {
    changed.push("didnt_fit");
  }
  if (prev.urgency !== next.urgency && next.urgency !== undefined) changed.push("urgency");
  return changed;
}

export function partialToFullExtraction(partial: PartialExtraction): ExtractionV1 {
  return {
    people: partial.people ?? null,
    medical: { ...partial.medical },
    hazards: { ...partial.hazards },
    needs: { ...partial.needs },
    mobility: partial.mobility ?? "unknown",
    floor: partial.floor ?? null,
    building_part: partial.building_part ?? "unknown",
    lift: partial.lift ?? "unknown",
    didnt_fit: partial.didnt_fit ?? false,
    urgency: partial.urgency ?? 0,
  };
}
