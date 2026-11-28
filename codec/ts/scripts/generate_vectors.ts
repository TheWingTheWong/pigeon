import { createHash } from "node:crypto";
import { writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import {
  BUILDING_PART_VALUES,
  EPOCH_UNIX_S,
  HAZARD_WIRE_KEYS,
  LIFT_VALUES,
  MEDICAL_WIRE_KEYS,
  MOBILITY_VALUES,
  NEED_WIRE_KEYS,
  SENDER_LANG_VALUES,
  decodePacket,
  encodePacket,
  triageScore,
  type PacketV1,
  type SparseLevel,
  type Urgency,
} from "../src/index.js";

const __dirname = dirname(fileURLToPath(import.meta.url));
const OUT_PATH = resolve(__dirname, "../../golden_vectors.json");

// Mulberry32 deterministic PRNG so vectors are 100% reproducible
function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const OLENA_PACKET: PacketV1 = {
  version: 1,
  flags: {
    didnt_fit: false,
    sender_confirmed: true,
    ack_requested: false,
    low_confidence: false,
  },
  timestamp_unix_s: EPOCH_UNIX_S + (6241 - 1) * 60, // 2026-01-05T08:00:00Z
  lat: 52.4569,
  lon: 13.3218,
  urgency: 3,
  people: 4,
  medical: {
    insulin: "critical",
    infant: "yes",
  },
  hazards: {
    cold: "yes",
  },
  needs: {
    heat: "yes",
    medication: "critical",
  },
  mobility: "needs_help",
  floor: 4,
  building_part: "unknown",
  lift: "broken",
  callback: false,
  sender_lang: "uk",
};

function makeBase(overrides: Partial<PacketV1> = {}): PacketV1 {
  return {
    version: 1,
    flags: {
      didnt_fit: false,
      sender_confirmed: false,
      ack_requested: false,
      low_confidence: false,
    },
    timestamp_unix_s: null,
    lat: null,
    lon: null,
    urgency: 0,
    people: null,
    medical: {},
    hazards: {},
    needs: {},
    mobility: "unknown",
    floor: null,
    building_part: "unknown",
    lift: "unknown",
    callback: false,
    sender_lang: "unknown",
    ...overrides,
  };
}

interface NamedPacket {
  id: string;
  description: string;
  packet: PacketV1;
}

function buildAllCases(): NamedPacket[] {
  const cases: NamedPacket[] = [];

  // 0: Canonical Olena Golden Vector (Floor 4, Card A Pen empty)
  cases.push({
    id: "v000_olena_golden",
    description: "Olena golden vector (Floor 4, Card A Pen empty)",
    packet: OLENA_PACKET,
  });

  // 1: Olena Card B (Pen full)
  cases.push({
    id: "v001_olena_card_b_pen_full",
    description: "Olena Floor 4 Card B (Pen full — insulin yes, medication no)",
    packet: {
      ...OLENA_PACKET,
      urgency: 2,
      medical: { insulin: "yes", infant: "yes" },
      needs: { heat: "yes", medication: "no" },
    },
  });

  // 2: Olena Card C (Sugar low — hypoglycemia trap: NO insulin, didnt_fit=true, urgency=3)
  cases.push({
    id: "v002_olena_card_c_sugar_low",
    description: "Olena Floor 4 Card C (Sugar low — hypoglycemia trap)",
    packet: {
      ...OLENA_PACKET,
      flags: { ...OLENA_PACKET.flags, didnt_fit: true },
      urgency: 3,
      medical: { infant: "yes" },
      needs: { heat: "yes" },
    },
  });

  // 3: All-zero / minimal unknown packet
  cases.push({
    id: "v003_minimal_all_unknown",
    description: "Minimal packet with all optional fields unknown",
    packet: makeBase(),
  });

  // 4: Maximum secondary triage score at urgency=2 (14,350 + 32,768 = 47,118)
  cases.push({
    id: "v004_max_secondary_urgency2",
    description: "Max secondary triage score at urgency=2 (verifies < urgency=3 base)",
    packet: makeBase({
      flags: {
        didnt_fit: true,
        sender_confirmed: true,
        ack_requested: true,
        low_confidence: true,
      },
      timestamp_unix_s: EPOCH_UNIX_S,
      lat: 90,
      lon: 180,
      urgency: 2,
      people: 15,
      medical: Object.fromEntries(MEDICAL_WIRE_KEYS.map((k) => [k, "critical"])),
      hazards: Object.fromEntries(HAZARD_WIRE_KEYS.map((k) => [k, "critical"])),
      needs: Object.fromEntries(NEED_WIRE_KEYS.map((k) => [k, "critical"])),
      mobility: "trapped",
      floor: 61,
      building_part: "other",
      lift: "broken",
      callback: true,
      sender_lang: "other",
    }),
  });

  // 5: Minimum urgency=3 (49,152)
  cases.push({
    id: "v005_min_urgency3",
    description: "Minimum urgency=3 packet with zero secondary modifiers",
    packet: makeBase({
      urgency: 3,
      lat: -90,
      lon: -180,
      floor: -1,
      timestamp_unix_s: EPOCH_UNIX_S + (0xffffff - 1) * 60, // max valid timestamp (2057)
    }),
  });

  // 6..21: Single medical key coverage (all 16 keys, alternating no/yes/critical)
  const levels: SparseLevel[] = ["no", "yes", "critical"];
  for (let i = 0; i < MEDICAL_WIRE_KEYS.length; i++) {
    const k = MEDICAL_WIRE_KEYS[i]!;
    const lvl = levels[i % 3]!;
    cases.push({
      id: `v${String(cases.length).padStart(3, "0")}_med_${k}_${lvl}`,
      description: `Single medical key ${k}=${lvl}`,
      packet: makeBase({
        medical: { [k]: lvl },
        urgency: lvl === "critical" ? 3 : lvl === "yes" ? 1 : 0,
        sender_lang: SENDER_LANG_VALUES[i % SENDER_LANG_VALUES.length]!,
      }),
    });
  }

  // 22..29: Single hazard key coverage (all 8 keys)
  for (let i = 0; i < HAZARD_WIRE_KEYS.length; i++) {
    const k = HAZARD_WIRE_KEYS[i]!;
    const lvl = levels[(i + 1) % 3]!;
    cases.push({
      id: `v${String(cases.length).padStart(3, "0")}_haz_${k}_${lvl}`,
      description: `Single hazard key ${k}=${lvl}`,
      packet: makeBase({
        hazards: { [k]: lvl },
        urgency: lvl === "critical" ? 3 : lvl === "yes" ? 2 : 0,
        floor: i - 1, // covers -1, 0, 1..6
      }),
    });
  }

  // 30..37: Single need key coverage (all 8 keys)
  for (let i = 0; i < NEED_WIRE_KEYS.length; i++) {
    const k = NEED_WIRE_KEYS[i]!;
    const lvl = levels[(i + 2) % 3]!;
    cases.push({
      id: `v${String(cases.length).padStart(3, "0")}_need_${k}_${lvl}`,
      description: `Single need key ${k}=${lvl}`,
      packet: makeBase({
        needs: { [k]: lvl },
        urgency: lvl === "critical" ? 2 : lvl === "yes" ? 1 : 0,
        lift: LIFT_VALUES[i % LIFT_VALUES.length]!,
      }),
    });
  }

  // 38..43: All mobility values
  for (const mobility of MOBILITY_VALUES) {
    cases.push({
      id: `v${String(cases.length).padStart(3, "0")}_mobility_${mobility}`,
      description: `Mobility=${mobility}`,
      packet: makeBase({
        mobility,
        urgency: mobility === "trapped" ? 3 : 1,
        people: 2,
      }),
    });
  }

  // 44..49: All building_part values
  for (const building_part of BUILDING_PART_VALUES) {
    cases.push({
      id: `v${String(cases.length).padStart(3, "0")}_bpart_${building_part}`,
      description: `Building part=${building_part}`,
      packet: makeBase({
        building_part,
        floor: 3,
        lift: "broken",
      }),
    });
  }

  // 50..56: All sender_lang values
  for (const sender_lang of SENDER_LANG_VALUES) {
    cases.push({
      id: `v${String(cases.length).padStart(3, "0")}_lang_${sender_lang}`,
      description: `Sender lang=${sender_lang}`,
      packet: makeBase({
        sender_lang,
        callback: sender_lang === "de" || sender_lang === "uk",
        floor: 5,
      }),
    });
  }

  // 57..72: All 16 flag combinations (b4..b7)
  for (let mask = 0; mask < 16; mask++) {
    cases.push({
      id: `v${String(cases.length).padStart(3, "0")}_flags_${mask.toString(2).padStart(4, "0")}`,
      description: `Flags bitmask 0b${mask.toString(2).padStart(4, "0")}`,
      packet: makeBase({
        flags: {
          didnt_fit: (mask & 8) !== 0,
          sender_confirmed: (mask & 4) !== 0,
          ack_requested: (mask & 2) !== 0,
          low_confidence: (mask & 1) !== 0,
        },
        people: (mask % 15) + 1,
      }),
    });
  }

  // 73..83: Olena across floors 2..12
  for (let floor = 2; floor <= 12; floor++) {
    cases.push({
      id: `v${String(cases.length).padStart(3, "0")}_olena_floor_${floor}`,
      description: `Olena Card A on floor ${floor}`,
      packet: {
        ...OLENA_PACKET,
        floor,
      },
    });
  }

  // 84..199: Deterministic seeded pseudo-random valid packets covering diverse Berlin & global scenarios
  const rand = mulberry32(20261128);
  const pick = <T>(arr: readonly T[]): T => arr[Math.floor(rand() * arr.length)]!;

  while (cases.length < 200) {
    const idx = cases.length;
    const hasGps = rand() > 0.15;
    const hasTime = rand() > 0.1;

    const medical: Partial<Record<(typeof MEDICAL_WIRE_KEYS)[number], SparseLevel>> = {};
    for (const k of MEDICAL_WIRE_KEYS) {
      const r = rand();
      if (r < 0.08) medical[k] = "no";
      else if (r < 0.2) medical[k] = "yes";
      else if (r < 0.27) medical[k] = "critical";
    }

    const hazards: Partial<Record<(typeof HAZARD_WIRE_KEYS)[number], SparseLevel>> = {};
    for (const k of HAZARD_WIRE_KEYS) {
      const r = rand();
      if (r < 0.1) hazards[k] = "no";
      else if (r < 0.24) hazards[k] = "yes";
      else if (r < 0.31) hazards[k] = "critical";
    }

    const needs: Partial<Record<(typeof NEED_WIRE_KEYS)[number], SparseLevel>> = {};
    for (const k of NEED_WIRE_KEYS) {
      const r = rand();
      if (r < 0.1) needs[k] = "no";
      else if (r < 0.26) needs[k] = "yes";
      else if (r < 0.34) needs[k] = "critical";
    }

    const floorRoll = rand();
    const floor =
      floorRoll < 0.15
        ? null
        : floorRoll < 0.25
          ? -1
          : floorRoll < 0.35
            ? 0
            : Math.floor(rand() * 61) + 1;

    const people = rand() < 0.2 ? null : Math.floor(rand() * 15) + 1;
    const lat = hasGps ? Number((rand() * 180 - 90).toFixed(5)) : null;
    const lon = hasGps ? Number((rand() * 360 - 180).toFixed(5)) : null;
    const timestamp_unix_s = hasTime
      ? EPOCH_UNIX_S + Math.floor(rand() * 5_000_000) * 60
      : null;

    cases.push({
      id: `v${String(idx).padStart(3, "0")}_seeded`,
      description: `Seeded comprehensive vector #${idx}`,
      packet: {
        version: 1,
        flags: {
          didnt_fit: rand() < 0.25,
          sender_confirmed: rand() < 0.7,
          ack_requested: rand() < 0.3,
          low_confidence: rand() < 0.15,
        },
        timestamp_unix_s,
        lat,
        lon,
        urgency: Math.floor(rand() * 4) as Urgency,
        people,
        medical,
        hazards,
        needs,
        mobility: pick(MOBILITY_VALUES),
        floor,
        building_part: pick(BUILDING_PART_VALUES),
        lift: pick(LIFT_VALUES),
        callback: rand() < 0.35,
        sender_lang: pick(SENDER_LANG_VALUES),
      },
    });
  }

  return cases;
}

const cases = buildAllCases();
const vectors = cases.map((c) => {
  const { bytes, hex, text } = encodePacket(c.packet);
  const { packet: unpacked } = decodePacket(text);
  const packet_hash = createHash("sha256").update(bytes).digest("hex");
  return {
    id: c.id,
    description: c.description,
    hex,
    text,
    packet_hash,
    triage_score: triageScore(unpacked),
    expected: unpacked,
  };
});

// Assert Olena golden vector invariants right here
if (vectors[0]!.hex !== "14001861CA9AF8897928D300000202000203010C237585") {
  throw new Error(`Olena hex mismatch: ${vectors[0]!.hex}`);
}
if (vectors[0]!.text !== "PGN1:2G01GREAKBW8JY98TC0000G20010608C4DTRA") {
  throw new Error(`Olena text mismatch: ${vectors[0]!.text}`);
}

const payload = {
  schema_version: "pigeon-packet-v1",
  count: vectors.length,
  vectors,
};

writeFileSync(OUT_PATH, JSON.stringify(payload, null, 2) + "\n", "utf8");
console.log(`Wrote ${vectors.length} golden vectors to ${OUT_PATH}`);
console.log(`Olena hex : ${vectors[0]!.hex}`);
console.log(`Olena text: ${vectors[0]!.text}`);
console.log(`Olena hash: ${vectors[0]!.packet_hash}`);
