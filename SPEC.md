# PIGEON — Frozen Engineering Specification (`SPEC.md` v2.0)

> **Status:** `v2.0-tri-ai-frozen` · **Repo:** `TheWingTheWong/pigeon` *(Private)* · **Companion Docs:** [`PIGEON_PERFECTED.md`](./PIGEON_PERFECTED.md) · [`EVAL.md`](./EVAL.md)  
> **Rule of the Freeze:** Every bit offset, sentinel, CRC polynomial, Base32 symbol, JSON key, ClickHouse table, and partner API contract below is **frozen** across all 3 parallel coding agents so every module snaps together with zero drift.

---

## 1. Frozen Wire Contract: `PacketV1` (184 Bits = 23 Bytes Exact)

All multi-bit integers are **zero-indexed, inclusive, MSB-first (big-endian bit stream)**. In TypeScript, pack/unpack strictly via `BigInt` or byte-wise shifts (**never** 32-bit JS bitwise `Number` ops!). Single canonical packer in TypeScript (`codec/ts/`); Python (`hub/codec.py`) is an **unpack-only port** tested against 200 TS-generated golden vectors.

### 1.1 Bit Layout (`bytes[0..22]`)

| Bytes | Bits | Width | Field | Owner | Frozen Canonical Encoding & Validation |
| :--- | :---: | :---: | :--- | :--- | :--- |
| `0` | `0..3` | 4 b | `version` | Codec | Constant `1` (`0b0001`). Reject any other version on unpack. |
| `0` | `4..7` | 4 b | `flags` | Model / UI | `b4: didnt_fit` *(single authoritative value in `data.didnt_fit`!)* · `b5: sender_confirmed` *(cleared on any edit!)* · `b6: ack_requested` · `b7: low_confidence`. |
| `1..3` | `8..31` | 24 b | `time_code` | Device Clock | `0` = unknown. Otherwise **`1 + floor((unix_s - 1767225600) / 60)`** in `1..0xFFFFFF` (minutes since `2026-01-01T00:00:00Z`; valid to 2057; avoids collision with `0`). |
| `4..6` | `32..55` | 24 b | `lat_q` | Device GPS | **`floor(((lat + 90.0) / 180.0) * 16777214 + 0.5)`** (`1.19 m` step). **`0xFFFFFF` = `GPS_UNKNOWN`** (all physical coordinates `[-90, +90]` representable!). Reject half-sentinel (`lat` unknown XOR `lon` unknown). |
| `7..9` | `56..79` | 24 b | `lon_q` | Device GPS | **`floor(((lon + 180.0) / 360.0) * 16777214 + 0.5)`** (`1.45 m` step at Berlin 52.5°N). **`0xFFFFFF` = `GPS_UNKNOWN`**. *(Header = 80 bits = 10 bytes, `bytes[0..9]`.)* |
| `10` | `80..81` | 2 b | `urgency` | **Model** | `0` check-in/info · `1` today · `2` within hours · `3` immediate/life-threatening |
| `10` | `82..85` | 4 b | `people` | **Model** | `0` unknown (`null`) · `1..14` exact · `15` = `15+` |
| `10..14` | `86..117` | 32 b | `medical[0..15]` | **Model** | 16 × 2 b (`00=unknown, 01=no, 10=yes, 11=critical`). **Fixed bit order (DO NOT REORDER):** `0:insulin, 1:dialysis, 2:oxygen, 3:powered_device, 4:cardiac, 5:breathing, 6:unconscious, 7:bleeding, 8:fracture, 9:burns, 10:hypothermia, 11:pregnancy, 12:infant, 13:elderly_frail, 14:medication_other, 15:mental_crisis` |
| `14..16` | `118..133` | 16 b | `hazards[0..7]` | **Model** | 8 × 2 b: `0:cold, 1:fire, 2:smoke_co, 3:gas, 4:water, 5:structural, 6:electrical, 7:violence` |
| `16..18` | `134..149` | 16 b | `needs[0..7]` | **Model** | 8 × 2 b: `0:heat, 1:water, 2:food, 3:power, 4:medication, 5:evacuation, 6:transport, 7:information` |
| `18..19` | `150..152` | 3 b | `mobility` | **Model** | `0:unknown, 1:ok, 2:needs_help, 3:wheelchair, 4:bedbound, 5:trapped` (`6..7` reject) |
| `19` | `153..158` | 6 b | `floor_enc` | **Model** | `0` unknown (`null`) · `1` basement (`-1`) · `2` ground (`0`) · `3..63` = `floor + 2` (floors `1..61`) |
| `19..20` | `159..161` | 3 b | `building_part` | **Model** | `0:unknown, 1:front, 2:rear, 3:side_wing, 4:courtyard, 5:other` (`6..7` reject) |
| `20` | `162..163` | 2 b | `lift` | **Model** | `0:unknown, 1:working, 2:broken, 3:none` |
| `20` | `164` | 1 b | `callback` | Sender UI | `1` iff sender has an available, consented reply route; default `0`. |
| `20` | `165..167` | 3 b | **`sender_lang`** | **Sender UI** | **Zero-byte-cost upgrade!** `0:unknown, 1:de, 2:en, 3:uk, 4:tr, 5:ar, 6:other` (`7` reject). Enables Ukrainian floor-offset note on Receiver AND Hub `didnt_fit` follow-up language over audio/QR! |
| `21..22` | `168..183` | 16 b | `crc16` | Codec | **CRC-16/CCITT-FALSE** over `bytes[0..20]` (`poly=0x1021, init=0xFFFF, refin=false, refout=false, xorout=0x0000`; check `b"123456789" == 0x29B1`). |
| **Total** | **`0..183`** | **184 b** | **`PacketV1`** | — | **23 bytes exact** (`80 b header + 88 b payload + 16 b CRC`) |

### 1.2 Text / QR / SMS Framing (`PGN1:` — 42 GSM-7 Characters)
- **Alphabet (Crockford Base32):** `0123456789ABCDEFGHJKMNPQRSTVWXYZ` (excludes `I, L, O, U`).
- **Bit Packing:** Append **1 zero bit at the right** (`(int(bytes) << 1)`, 185 bits → 37 five-bit symbols), prefixed with literal **`PGN1:`** → **42 uppercase GSM-7 characters** (`26.25%` of 160-char SMS segment).
- **QR Code:** Force **uppercase Alphanumeric Mode** (Version 2-M `25×25` or Version 3-M `29×29` with quiet zone) for fast low-light phone scanning.
- **Strict vs Manual Decode:** Machine SMS ingress accepts ONLY exact 42-char canonical `PGN1:...` with zero pad bit `0`. Manual paste UI normalizes whitespace, lowercase, and `I/L→1, O→0` before CRC check.
- **Deduplication Key:** `packet_hash = sha256(bytes[0..22]).hexdigest()` (64 lowercase hex chars).

### 1.3 Verified Bit-Exact Golden Vector — Olena (Floor 4)
Programmatically verified (`CRC-16("123456789") == 0x29B1`, Crockford round-trip exact):
- **Inputs:** `ts = 2026-01-05T08:00:00Z` (`time_code = 6241`), `lat = 52.4569` (`0xCA9AF8`), `lon = 13.3218` (`0x897928`), `sender_confirmed = 1`, `urgency = 3`, `people = 4`, `medical = {insulin: critical, infant: yes}` *(NO `elderly_frail`!)*, `hazards = {cold: yes}`, `needs = {heat: yes, medication: critical}`, `mobility = needs_help`, `floor = 4`, `building_part = unknown`, `lift = broken`, `callback = 0`, `sender_lang = uk (3)`.
```text
Header  (bytes  0..9) : 14 00 18 61 CA 9A F8 89 79 28
Payload (bytes 10..20): D3 00 00 02 02 00 02 03 01 0C 23
CRC-16  (bytes 21..22): 75 85
Full Hex (23 bytes)   : 14001861CA9AF8897928D300000202000203010C237585
SMS / QR (42 chars)   : PGN1:2G01GREAKBW8JY98TC0000G20010608C4DTRA
```

### 1.4 Overflow-Proof `triage_score` (Identical in TS, Python & ClickHouse SQL)
Secondary terms sum to at most `14,350 < 16,384`, guaranteeing urgency-2 can **never** overtake urgency-3:
```text
triage_score =
    16384 * urgency
  +   500 * count_critical(medical)
  +   400 * count_critical(hazards)
  +   300 * count_critical(needs)
  +   450 * (mobility == 'trapped')
  +   150 * (lift == 'broken' AND floor IS NOT NULL AND floor >= 3)
  +   100 * (medical.infant IN ('yes', 'critical'))
  +    50 * flags.didnt_fit
-- Tie-break: ORDER BY triage_score DESC, (time_code == 0) ASC, time_code ASC, packet_hash ASC
```
*(Olena Tuned = `50,202`; if Base drops insulin & urgency `3→2` = `33,018`.)*

---

## 2. Strict Model Extraction Schema (`codec/extraction.schema.json`)

Exact 10-key causal ordering (**`urgency` LAST**, alphabetical sub-keys matching GBNF order so training targets never fight `json_schema` decoding!). Reject duplicate JSON keys before schema validation.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "PigeonRescueExtractionV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "people", "medical", "hazards", "needs", "mobility",
    "floor", "building_part", "lift", "didnt_fit", "urgency"
  ],
  "properties": {
    "people": { "anyOf": [{ "type": "integer", "minimum": 1, "maximum": 15 }, { "type": "null" }] },
    "medical": {
      "type": "object", "additionalProperties": false,
      "properties": {
        "bleeding":         { "type": "string", "enum": ["no", "yes", "critical"] },
        "breathing":        { "type": "string", "enum": ["no", "yes", "critical"] },
        "burns":            { "type": "string", "enum": ["no", "yes", "critical"] },
        "cardiac":          { "type": "string", "enum": ["no", "yes", "critical"] },
        "dialysis":         { "type": "string", "enum": ["no", "yes", "critical"] },
        "elderly_frail":    { "type": "string", "enum": ["no", "yes", "critical"] },
        "fracture":         { "type": "string", "enum": ["no", "yes", "critical"] },
        "hypothermia":      { "type": "string", "enum": ["no", "yes", "critical"] },
        "infant":           { "type": "string", "enum": ["no", "yes", "critical"] },
        "insulin":          { "type": "string", "enum": ["no", "yes", "critical"] },
        "medication_other": { "type": "string", "enum": ["no", "yes", "critical"] },
        "mental_crisis":    { "type": "string", "enum": ["no", "yes", "critical"] },
        "oxygen":           { "type": "string", "enum": ["no", "yes", "critical"] },
        "powered_device":   { "type": "string", "enum": ["no", "yes", "critical"] },
        "pregnancy":        { "type": "string", "enum": ["no", "yes", "critical"] },
        "unconscious":      { "type": "string", "enum": ["no", "yes", "critical"] }
      }
    },
    "hazards": {
      "type": "object", "additionalProperties": false,
      "properties": {
        "cold":       { "type": "string", "enum": ["no", "yes", "critical"] },
        "electrical": { "type": "string", "enum": ["no", "yes", "critical"] },
        "fire":       { "type": "string", "enum": ["no", "yes", "critical"] },
        "gas":        { "type": "string", "enum": ["no", "yes", "critical"] },
        "smoke_co":   { "type": "string", "enum": ["no", "yes", "critical"] },
        "structural": { "type": "string", "enum": ["no", "yes", "critical"] },
        "violence":   { "type": "string", "enum": ["no", "yes", "critical"] },
        "water":      { "type": "string", "enum": ["no", "yes", "critical"] }
      }
    },
    "needs": {
      "type": "object", "additionalProperties": false,
      "properties": {
        "evacuation":  { "type": "string", "enum": ["no", "yes", "critical"] },
        "food":        { "type": "string", "enum": ["no", "yes", "critical"] },
        "heat":        { "type": "string", "enum": ["no", "yes", "critical"] },
        "information": { "type": "string", "enum": ["no", "yes", "critical"] },
        "medication":  { "type": "string", "enum": ["no", "yes", "critical"] },
        "power":       { "type": "string", "enum": ["no", "yes", "critical"] },
        "transport":   { "type": "string", "enum": ["no", "yes", "critical"] },
        "water":       { "type": "string", "enum": ["no", "yes", "critical"] }
      }
    },
    "mobility":      { "type": "string", "enum": ["unknown", "ok", "needs_help", "wheelchair", "bedbound", "trapped"] },
    "floor":         { "anyOf": [{ "type": "integer", "minimum": -1, "maximum": 61 }, { "type": "null" }] },
    "building_part": { "type": "string", "enum": ["unknown", "front", "rear", "side_wing", "courtyard", "other"] },
    "lift":          { "type": "string", "enum": ["unknown", "working", "broken", "none"] },
    "didnt_fit":     { "type": "boolean" },
    "urgency":       { "type": "integer", "enum": [0, 1, 2, 3] }
  }
}
```

---

## 3. Deterministic Zero-AI Renderer, Offline Sender & Receiver PWA

### 3.1 Pure Template Renderer (`render/`, Zero AI, Zero XSS)
- **Strict Clinical Phrasing (Never Give Treatment Orders!):** Render `medical.insulin == "critical"` in German as **`Insulinvorrat laut Meldung aufgebraucht`** (never *"Insulin geben"*!).
- **Ukrainian Floor-Offset Notice:** When `sender_lang == uk` and `floor >= 1`, append **`(ukr. Zählung: EG = 1)`** right next to `gemeldete Etage: {floor}` so Berlin rescuers don't search one floor too high!
- **Explicit `"no"` Rendering:** Render explicit `"no"` values visibly with neutral teal badges (distinct from omitted/unknown).
- **Arabic RTL:** Real `dir="rtl"` with bidi isolation (`<bdi>`) around numerals and CRC hex. Mark any unreviewed language template as a draft. Render strictly via text nodes (zero `innerHTML` / `dangerouslySetInnerHTML`).

### 3.2 Offline Sender Kiosk (`sender/`, Vite + TS)
- **Hard Offline Invariant:** CSP `default-src 'self'; connect-src 'self' http://127.0.0.1:8080 http://127.0.0.1:8081 http://127.0.0.1:8787;` — zero cloud SDK imports.
- **Dual Mode Built Once (Powers Tap-Form Study!):** Screen 1 offers both **Free-Text → Auto-Filled Confirmation Card** AND **Direct Manual Form Mode** (the exact same Confirmation Card editor starting empty, with built-in stopwatch & JSONL trial logger for the Sun 08:15 A/B study!).
- **Live Byte Meters (100% Honest, Computed Live):** `TextEncoder` UTF-8, `CompressionStream("gzip")`, Brotli, `140 B` `ggwave` profile ceiling (`REFUSED` stamped ONLY on bars > 140 B!), GSM-7 vs UCS-2 SMS segments, and flat `23 B` / `42 c` PIGEON bar.
- **Transmission:** Simultaneous **QR Code** (always visible, uppercase Alphanumeric) + **Audible `ggwave`** button + native `sms:+<DEMO_NUMBER>?&body=PGN1:...` deep link.
  - **Binary `ggwave` Gate:** Before hall testing, verify `0x00`, `0x80`, `0xFF` round-trip byte-exact through the pinned `ggwave-wasm` wrapper! If the JS wrapper mangles bytes >127, transmit the exact **42-byte ASCII `PGN1:...`** frame and label it honestly (*"23-byte packet in 42-byte ASCII audio framing"*).

### 3.3 Offline Zero-AI Receiver PWA (`receiver/`, `≤200 KB` gzipped)
- Preinstalled via HTTPS while connected; precaches 100% of JS/CSS/WASM/JSON templates in Service Worker (`CacheFirst`). Verified cold-launch in Airplane Mode with zero network requests and zero AI code.
- **Audio Capture Rule:** Call `getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } })` (otherwise Chrome erases `ggwave` tones!) and pass exact `AudioContext.sampleRate` to `ggwave`.
- **Fallback UX:** Keep camera QR scanner as an instant 1-tap button (or concurrent ONLY if 10/10 phone tests pass without early-scan glitches) + manual paste fallback.
- **Instant Language Switch (`DE | EN | UK | TR | AR`):** `<1 ms` pure lookup switch proving zero AI on the phone, plus visible `CRC 7585 · VERIFIED` badge matching the projector!

---

## 4. Hardware Split: ASUS Ascent GX10 vs. MacBook Air M2 (8 GB)

- **Pin `llama.cpp` revision `b12774`** (matching brew `llama-server` on the Air!) on BOTH Mac & GX10.
- **Gate 0 Smoke (Sat 22:15, 10 min):** Test `Qwen3.5-2B` merge (`tools/distil-hackathon/examples/tools/merge.py` → `AutoModelForImageTextToText`) → `convert_hf_to_gguf.py` → `llama-quantize Q4_K_M` on GX10 → `scp` to M2 Air → verify JSON output with `--jinja --chat-template-kwargs '{"enable_thinking":false}'`.
  - **If Green in 10 min:** Primary = **`Qwen3.5-2B`** (`Q4_K_M`, ~1.3 GB) + **`Qwen3.5-0.8B`** (`Q8_0`, ~0.77 GB) using dual local servers (`:8080` tuned, `:8081` base; ~3.4 GB total on 8 GB Air with Chrome/IDE closed; Safari for stage!).
  - **If ANY Snag:** Switch instantly to already-cached **`Qwen3-1.7B`** (`Q4_K_M` + F16 LoRA via `convert_lora_to_gguf.py --base`, single server `~1.65 GB` RSS) + **`Qwen3-0.6B`** (`Q8_0`)!
- **GX10 Sweep Server (Build/Eval ONLY — Never on Stage!):**
  ```bash
  ./build/bin/llama-server -m r2.gguf --jinja --chat-template-kwargs '{"enable_thinking":false}' \
    -np 16 -c 65536 --host 127.0.0.1 --port 8090
  ```
- **M2 Air Stage Gate:** Measure warm `p50` & `p95` across 20 multilingual prompts ON the Air (require `p95 ≤ 5 s`, zero swap thrash, 3 consecutive fresh offline runs with different floors).

---

## 5. Connected Hub (`hub/`) — 5 Frozen Must Partners + Conditional Gradium TTS

Single-worker FastAPI (`uvicorn hub.main:app --workers 1`) deployed on HTTPS (`cloudflared` / Fly.io) so Vonage webhooks work while the M2 Air is in Airplane Mode.

### 5.1 ClickHouse Embedded `chDB` 3-Table Dedup-Safe DDL (`hub/db/schema.sql`)
*(Fixes BOTH v1 bugs: zero double-counting AND late duplicates never overwrite `status='dispatched'` back to `'open'`!)*
```sql
CREATE DATABASE IF NOT EXISTS pigeon;

-- 1. Immutable canonical packet facts (1 row per unique 23-byte packet)
CREATE TABLE IF NOT EXISTS pigeon.packets (
    packet_hash      FixedString(64),
    packet_hex       FixedString(46),
    packet_ts        Nullable(DateTime('UTC')),
    lat              Nullable(Float64),
    lon              Nullable(Float64),
    urgency          UInt8,
    people           UInt8,
    medical_insulin  UInt8,
    medical_map      Map(LowCardinality(String), UInt8),
    hazards_map      Map(LowCardinality(String), UInt8),
    needs_map        Map(LowCardinality(String), UInt8),
    mobility         LowCardinality(String),
    floor            Nullable(Int8),
    building_part    LowCardinality(String),
    lift             LowCardinality(String),
    sender_lang      LowCardinality(String),
    flags_didnt_fit  UInt8,
    flags_confirmed  UInt8,
    triage_score     Int32,
    first_seen_at    DateTime64(3, 'UTC')
) ENGINE = ReplacingMergeTree(first_seen_at)
ORDER BY (packet_hash);

-- 2. Mutable operational workflow state (NEVER overwritten by duplicate packet arrivals!)
CREATE TABLE IF NOT EXISTS pigeon.packet_status (
    packet_hash      FixedString(64),
    status           LowCardinality(String), -- 'open' | 'acknowledged' | 'dispatched' | 'resolved'
    assigned_unit    LowCardinality(String),
    updated_by       String,
    updated_at       DateTime64(3, 'UTC')
) ENGINE = ReplacingMergeTree(updated_at)
ORDER BY (packet_hash);

-- 3. Multi-channel arrival audit log (proves "same 23 bytes arrived via Audio + SMS, stored once")
CREATE TABLE IF NOT EXISTS pigeon.arrivals (
    arrival_id       UUID DEFAULT generateUUIDv4(),
    packet_hash      FixedString(64),
    source_channel   LowCardinality(String), -- 'ggwave' | 'qr' | 'bus_sync' | 'vonage_sms'
    sender_ref_hash  String,
    received_at      DateTime64(3, 'UTC') DEFAULT now64(3)
) ENGINE = MergeTree()
ORDER BY (received_at, packet_hash);

-- 4. Eval benchmark warehouse
CREATE TABLE IF NOT EXISTS pigeon.eval_predictions (
    run_id LowCardinality(String), model_name LowCardinality(String), decoding LowCardinality(String),
    dataset_split LowCardinality(String), example_id String, language LowCardinality(String),
    complete_exact UInt8, strict_safety UInt8, crit_tp UInt8, crit_fn UInt8, crit_fp UInt8,
    latency_ms Float32, raw_utf8_bytes UInt16, gzip_bytes UInt16, brotli_bytes UInt16
) ENGINE = MergeTree()
ORDER BY (dataset_split, model_name, language, example_id);
```
*(Always query parameterized `{name:Type}` via `chdb.session.Session("state/chdb")`; aggregate counts strictly with `uniqExact(packet_hash)` — zero Python f-string SQL for Aikido!)*

### 5.2 Vonage (`Messages API` + `Verify v2`)
- **Inbound SMS (`POST /api/webhooks/vonage/inbound`):** Verify HS256 JWT signature + SHA-256 `payload_hash` over **raw request bytes**, bind expected virtual number, parse exact 42-char `PGN1:...`, verify CRC-16, commit idempotently to `chDB` (`packets` + `arrivals`), return `200 OK`.
- **Responder 2FA (`POST /api/auth/verify/{start,check}`):** Bound strictly to an **already-authenticated, allowlisted responder account** (never let an arbitrary caller supply a phone number to mint a dispatcher role!). Calls `POST https://api.nexmo.com/v2/verify/` (`brand="Pigeon"`, `code_length=6`, `locale="de-de"`, SMS channel) → on `status == "completed"`, sets `HttpOnly; Secure; SameSite=Strict` 4 h session cookie unlocking exact floor/coordinates & outbound ACK SMS (`POST https://api.nexmo.com/v1/messages` to authorized test handset only).

### 5.3 Google Gemini (`google-genai` SDK — Live Core Path)
- **Live Model Pinning (Never Hardcode `gemini-2.5-flash`!):** At startup, enumerate `[m.name.removeprefix("models/") for m in client.models.list() if "generateContent" in (m.supported_actions or [])]`, assert `os.environ["GEMINI_MODEL"]` (e.g., `gemini-3.8-flash`) is present, and display the pinned ID in the Hub footer.
- **Grounded `CoordinatorBrief` (`POST /api/brief/synthesize`):** Feeds bounded, redacted, synthetic ClickHouse rows (zero raw text, zero phone numbers, zero exact coords!) with `response_mime_type="application/json"`, `response_json_schema=CoordinatorBrief`, `temperature=0`. Groups logistical blockers (e.g., broken lift + high floor vs missing location) and proposes `<70`-char `didnt_fit` follow-up questions in `sender_lang`.
- **Hard Guardrail:** Backend verifies EVERY cited `packet_hash` exists in the exact ClickHouse snapshot and verifies every count against SQL before returning to the right-hand Hub column (**Left Column = Verified 0% AI Packet · Right Column = Gemini Handoff Brief**).

### 5.4 Aikido Security & Conditional Gradium TTS
- **Aikido Security (`€1,000`):** Connect repo at first push (`Sat 22:30`) + run `aikido-local-scanner scan . --repositoryname PIGEON --branchname main --scan-types code dependencies secrets --secrets-scanning-full-git-history --fail-on high --no-snippets` on release commit. Record real finding IDs + commit fixes + clean rescan in `SECURITY.md`.
- **Gradium (Conditional P1 — Gate 08:00):** Single **"Briefing vorlesen"** button calling `await client.tts(setup={"voice_id": de_voice_id, "output_format": "wav"}, text=validated_german_brief)` and returning `audio/wav`. Zero ASR/AudioWorklet!
