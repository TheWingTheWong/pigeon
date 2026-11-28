# PIGEON — Frozen Engineering Specification (`SPEC.md` v3.0)

> **Status:** `v3.0-tri-ai-frozen` *(Zero wire changes from v2.0; adds Streaming Form, 23-Square Band, Diff Theatre, Whole-Room `#PGN1:` Fragment QR, and Tap-to-Tamper CRC Proof)*  
> **Repo:** `TheWingTheWong/pigeon` *(Private)* · **Companion Docs:** [`PIGEON_PERFECTED.md`](./PIGEON_PERFECTED.md) · [`EVAL.md`](./EVAL.md)  
> **Rule of the Freeze:** Every bit offset, sentinel, CRC polynomial, Base32 symbol, JSON key, ClickHouse table, and UI contract below is **frozen** across Agents A, B, and C.

---

## 1. Frozen Wire Contract: `PacketV1` (184 Bits = 23 Bytes Exact — Unchanged From v2.0)

All multi-bit integers are **zero-indexed, inclusive, MSB-first (big-endian bit stream)**. In TypeScript, pack/unpack strictly via `BigInt` or byte-wise shifts (**never** 32-bit JS `Number` ops!). Single canonical packer in TypeScript (`codec/ts/`); Python (`hub/codec.py`) is an **unpack-only port** verified against 200 TS-generated golden vectors.

### 1.1 Bit Layout (`bytes[0..22]`)

| Bytes | Bits | Width | Field | Owner | Frozen Canonical Encoding & Validation |
| :--- | :---: | :---: | :--- | :--- | :--- |
| `0` | `0..3` | 4 b | `version` | Codec | Constant `1` (`0b0001`). Reject any other version on unpack. |
| `0` | `4..7` | 4 b | `flags` | Model / UI | `b4: didnt_fit` *(single authoritative value in `data.didnt_fit`)* · `b5: sender_confirmed` *(cleared on any edit)* · `b6: ack_requested` · `b7: low_confidence`. |
| `1..3` | `8..31` | 24 b | `time_code` | Device Clock | `0` = unknown. Otherwise **`1 + floor((unix_s - 1767225600) / 60)`** in `1..0xFFFFFF` (minutes since `2026-01-01T00:00:00Z`; valid through 2057). |
| `4..6` | `32..55` | 24 b | `lat_q` | Device GPS | **`floor(((lat + 90.0) / 180.0) * 16777214 + 0.5)`** (`1.19 m` step). **`0xFFFFFF` = `GPS_UNKNOWN`**. Reject half-sentinel (`lat` unknown XOR `lon` unknown). |
| `7..9` | `56..79` | 24 b | `lon_q` | Device GPS | **`floor(((lon + 180.0) / 360.0) * 16777214 + 0.5)`** (`1.45 m` step at Berlin 52.5°N). **`0xFFFFFF` = `GPS_UNKNOWN`**. *(Header = 80 b = 10 B.)* |
| `10` | `80..81` | 2 b | `urgency` | **Model** | `0` check-in/info · `1` today · `2` within hours · `3` immediate/life-threatening |
| `10` | `82..85` | 4 b | `people` | **Model** | `0` unknown (`null`) · `1..14` exact · `15` = `15+` |
| `10..14` | `86..117` | 32 b | `medical[0..15]` | **Model** | 16 × 2 b (`00=unknown, 01=no, 10=yes, 11=critical`). **Fixed bit order:** `0:insulin, 1:dialysis, 2:oxygen, 3:powered_device, 4:cardiac, 5:breathing, 6:unconscious, 7:bleeding, 8:fracture, 9:burns, 10:hypothermia, 11:pregnancy, 12:infant, 13:elderly_frail, 14:medication_other, 15:mental_crisis` |
| `14..16` | `118..133` | 16 b | `hazards[0..7]` | **Model** | 8 × 2 b: `0:cold, 1:fire, 2:smoke_co, 3:gas, 4:water, 5:structural, 6:electrical, 7:violence` |
| `16..18` | `134..149` | 16 b | `needs[0..7]` | **Model** | 8 × 2 b: `0:heat, 1:water, 2:food, 3:power, 4:medication, 5:evacuation, 6:transport, 7:information` |
| `18..19` | `150..152` | 3 b | `mobility` | **Model** | `0:unknown, 1:ok, 2:needs_help, 3:wheelchair, 4:bedbound, 5:trapped` (`6..7` reject) |
| `19` | `153..158` | 6 b | `floor_enc` | **Model** | `0` unknown (`null`) · `1` basement (`-1`) · `2` ground (`0`) · `3..63` = `floor + 2` (floors `1..61`) |
| `19..20` | `159..161` | 3 b | `building_part` | **Model** | `0:unknown, 1:front, 2:rear, 3:side_wing, 4:courtyard, 5:other` (`6..7` reject) |
| `20` | `162..163` | 2 b | `lift` | **Model** | `0:unknown, 1:working, 2:broken, 3:none` |
| `20` | `164` | 1 b | `callback` | Sender UI | `1` iff sender has an available, consented reply route; default `0`. |
| `20` | `165..167` | 3 b | `sender_lang` | Sender UI | `0:unknown, 1:de, 2:en, 3:uk, 4:tr, 5:ar, 6:other` (`7` reject). Enables Ukrainian floor-offset note on Receiver AND Hub follow-up language! |
| `21..22` | `168..183` | 16 b | `crc16` | Codec | **CRC-16/CCITT-FALSE** over `bytes[0..20]` (`poly=0x1021, init=0xFFFF, xorout=0x0000`; check `b"123456789" == 0x29B1`). Guaranteed to catch EVERY ≤16-bit burst (incl. any 1-char 5-bit Base32 tamper!). |
| **Total** | **`0..183`** | **184 b** | **`PacketV1`** | — | **23 bytes exact** |

### 1.2 Text / QR / URL-Fragment Framing (`PGN1:` — 42 GSM-7 Characters)
- **Alphabet (Crockford Base32):** `0123456789ABCDEFGHJKMNPQRSTVWXYZ` (`(int(bytes) << 1)` → 37 symbols + `PGN1:` = **42 uppercase GSM-7 chars**).
- **Two QR Modes:**
  1. **Raw Offline QR (for Airplane-Mode phone scanner & SMS):** `PGN1:<37-char-Base32>` (uppercase Alphanumeric Mode).
  2. **Whole-Room Auditorium QR (v3.0 Proof P2):** `https://<receiver-host>/r#PGN1:<37-char-Base32>` — the packet sits strictly in the **URL fragment (`#...`)**, which browsers **never transmit to any HTTP server**! The static Vercel PWA decodes the fragment client-side and renders immediately in `navigator.language` (`de|en|uk|tr|ar`, fallback `en`).
- **Deduplication Key:** `packet_hash = sha256(bytes[0..22]).hexdigest()`.

### 1.3 Verified Bit-Exact Golden Vector — Olena (Floor 4, Card A *Pen empty*)
```text
Header  (bytes  0..9) : 14 00 18 61 CA 9A F8 89 79 28
Payload (bytes 10..20): D3 00 00 02 02 00 02 03 01 0C 23
CRC-16  (bytes 21..22): 75 85
Full Hex (23 bytes)   : 14001861CA9AF8897928D300000202000203010C237585
SMS / QR (42 chars)   : PGN1:2G01GREAKBW8JY98TC0000G20010608C4DTRA
```
- **Overflow-Proof `triage_score`:** `16384*urgency + 500*med_crit + 400*haz_crit + 300*need_crit + 450*is_trapped + 150*(lift_broken & floor>=3) + 100*(infant in yes|crit) + 50*didnt_fit` (secondary max `14,350 < 16,384`).

---

## 2. Strict Extraction Schema (`codec/extraction.schema.json`)

Exact 10-key causal order (**`urgency` LAST**, alphabetical sub-keys matching GBNF order): `people`, `medical` (16 keys), `hazards` (8 keys), `needs` (8 keys), `mobility`, `floor`, `building_part`, `lift`, `didnt_fit`, `urgency`. *(Full JSON Schema unchanged from v2.0; reject duplicate JSON keys before schema validation.)*

---

## 3. v3.0 Visual & Interactive Contracts (Zero Wire Changes!)

### 3.1 The 23-Square Band (`WireStrip.tsx`, Shared by Sender & Receiver)
- **Visual Spec:** Single horizontal row of **23 large squares** (`00`..`22`, 64 px wide on 1440×900 projector) on matte charcoal `#0E1012` with mono hex byte labels:
  - `00–09` Slate Grey (`TIME + GPS`, device-owned)
  - `10–20` Amber / Crimson (`RESCUE STATE`, fills from confirmed/streamed `Uint8Array`, pulsing the exact byte cell when a field updates)
  - `21–22` Emerald Green (`INTEGRITY SEAL`, turns Crimson `#EF4444` immediately on any CRC mismatch!)
- Reused identically at the top of the Receiver phone so Row 20 sees the **exact same 23 cells** cross the air gap.

### 3.2 The Streaming Form (`StreamingForm.tsx`, Sender Stage View)
- Displays all **39 fields** above the Band (16 medical 2×8 + 8 hazards + 8 needs + 7 scalar chips) using strictly 4 high-contrast states readable from Row 20: **outline = not said (`unknown`)**, **teal = `no`**, **amber = `yes`**, **red = `critical`**.
- **Honest Token-Driven Fill:** `llama-server` runs with `stream: true` and `response_format: {type: "json_schema", ...}`. As each JSON key finishes streaming, the client parses partial JSON and ticks the matching box + pulses its Band square immediately. **Urgency (largest cell) lights LAST** because `urgency` is literally the final key in the schema. **Zero fake word-to-box attribution.**
- **Stage Picker:** Floor stepper (`2..12`) + 3 Condition Cards (*Pen empty · Pen full · Sugar low*) mutating ONLY the visible Ukrainian source text before live inference.
- **Confirmation Card:** Renders the packed 23 bytes back in Ukrainian (via `render/`); doubles as the manual edit / undo form.

### 3.3 Diff Theatre (`DiffTheatre.tsx`, `Fine-tune: ON / OFF`)
- Flips request target between `:8080` (Tuned GGUF) and `:8081` (Base GGUF) using the **exact same message, system prompt, `json_schema`, and temperature `0`**.
- Renders **3 columns** through the **exact same zero-AI English template** (`What she wrote (gloss)` | `Base model's packet` | `Pigeon's packet`).
- Every field mismatch highlights red with a plain tag: **`not said`** (Base invented a fact where gold is `unknown`), **`downgraded`** (missed/lowered critical), or **`wrong treatment`** (e.g., Base ticking `insulin` on *Sugar low*).

### 3.4 Zero-AI Offline Receiver PWA (`receiver/`, `≤200 KB` gzipped, Vercel Static + Offline SW)
- **URL Fragment Ingest (`/r#PGN1:...`):** Service worker precaches 100% of assets (`CacheFirst`). Opening `/r#PGN1:...` decodes strictly in-browser (0 bytes sent to server!), selects `navigator.language` (`de|en|uk|tr|ar`, fallback `en`), and renders the Rescue Card + Band instantly.
- **Airplane-Mode Phone Mode:** Cold-launches offline; scans QR (1-tap camera) or decodes `ggwave` (`echoCancellation/noiseSuppression/autoGainControl: false`; verify `0x00/0x80/0xFF` binary round-trip gate before hall test!); switches languages (`DE | EN | UK | TR | AR`) in `<1 ms` from the same 23 bytes.
- **Ukrainian Floor Note & Safe Clinical Phrasing:** Renders `insulin=critical` as **`Insulinvorrat laut Meldung aufgebraucht`** (never an instruction to administer!) and appends **`(ukr. Zählung: EG = 1)`** when `sender_lang == uk && floor >= 1`.
- **"Break It" Tap-to-Tamper (`TamperControl.tsx`):** Tapping any Base32 character steps it deterministically to the **next symbol in Crockford's 32-char alphabet** (preventing `O→0` / `I/L→1` alias no-ops!), feeds the modified string to the real CRC decoder, turns the tampered cell + CRC cells red, and withholds the card behind **`Prüfsumme falsch. Nicht verwenden.`** Tapping again restores the original symbol.

---

## 4. Hardware Split (GX10 ↔ M2 Air, `llama.cpp b12774`) & 5-Partner Blackout Line Hub

- **Hardware Split:** Pin `llama.cpp` revision `b12774` on BOTH GX10 and M2 Air. **Gate 0 (`22:20`, 10 min):** test `Qwen3.5-2B` merge (`merge.py` → `Q4_K_M`) on GX10 → JSON smoke on Air (`--jinja --chat-template-kwargs '{"enable_thinking":false}'`). If green, serve dual `:8080` Tuned + `:8081` Base (`~3.4 GB` RSS on 8 GB Air with Chrome/IDE closed, Safari for stage); if ANY snag, switch instantly to cached `Qwen3-1.7B` (`--lora`, single server `~1.65 GB` RSS).
- **Connected Hub (`hub/`, Single-Worker FastAPI + 5 Frozen Must Partners):**
  1. **Distil Labs:** Offline edge encoder (`sender/`).
  2. **ClickHouse (`chDB`):** Embedded `chdb.session.Session("state/chdb")` with 3 dedup-safe tables (**`packets`** immutable, **`packet_status`** `ReplacingMergeTree(updated_at)` so late duplicates never reset `dispatched` → `open`, **`arrivals`** `MergeTree` + **`eval_predictions`**), queried with parameterized SQL and `uniqExact(packet_hash)`.
  3. **Vonage (`Messages API` + `Verify v2`):** Inbound 42-char `PGN1:` SMS webhook verified via HS256 JWT + raw-body SHA-256 `payload_hash`; `Verify v2` 2FA strictly bound to an allowlisted responder account unlocking exact floor/GPS + outbound demo ACK SMS.
  4. **Google Gemini (`google-genai` Live Core Path):** Startup-verified `GEMINI_MODEL` via `client.models.list()` (e.g., `gemini-3.8-flash`; NEVER `gemini-2.5-flash`!). Takes bounded, redacted ClickHouse rows (zero raw text, zero phone numbers, zero exact coords) → `CoordinatorBrief` grouping logistical blockers + `<70`-char `didnt_fit` follow-ups in `sender_lang`. Backend rejects any output citing an unverified `packet_hash` and never alters any packet.
  5. **Aikido Security (`€1,000`):** Connect GitHub App at first push (`22:20`) + run `aikido-local-scanner` (`--scan-types code dependencies secrets --secrets-scanning-full-git-history --fail-on high --no-snippets`) on release commit; log real findings & fixes in `SECURITY.md`.
  - *(Conditional P1 — Gate `08:00`: **Gradium TTS-only** single "Briefing vorlesen" German WAV button; hard-cut ASR/AudioWorklet & Tavily.)*
