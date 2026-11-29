# PIGEON — Offline 23-Byte Multilingual Emergency Distillation

> **Do the translation before the blackout. Send the rescue state, not words.**  
> Every German sentence on the rescuer's phone was written by a human before the blackout. During a crisis, an offline distilled model turns panicked text in 5 languages (`de`, `en`, `uk`, `tr`, `ar`) into a **23-byte language-free binary packet**, verified by the sender in her own language, and rendered deterministically on any phone with **zero AI**.

**Live Zero-AI Offline Receiver PWA:** [`https://pigeon-receiver.vercel.app`](https://pigeon-receiver.vercel.app) (`193.80 KB` gzipped · CacheFirst offline Service Worker)  
**Try the frozen 23-byte Olena packet in your own browser language (zero bytes sent to server):**  
[`https://pigeon-receiver.vercel.app/r#PGN1:2G01GREAKBW8JY98TC0000G20010608C4DTRA`](https://pigeon-receiver.vercel.app/r#PGN1:2G01GREAKBW8JY98TC0000G20010608C4DTRA)

---

## 1. Architecture

```mermaid
flowchart LR
  S["Offline Sender (M2 Air)<br/>Qwen3.5-2B GGUF via llama-server<br/>Streaming Form + 23-Byte Band + Confirmation Card"]
  P["PacketV1 (23 Bytes / 184 Bits)<br/>CRC-16/CCITT-FALSE + Crockford Base32<br/>42-char PGN1:..."]
  R["Zero-AI Offline Receiver PWA<br/>pigeon-receiver.vercel.app (193.80 KB gz)<br/>DE | EN | UK | TR | AR · Tap-to-Tamper CRC"]
  H["5-Partner Blackout Line Hub (FastAPI)<br/>ClickHouse chDB (3-table dedup)<br/>Vonage HS256 SMS + Verify v2 Allowlist<br/>Live-Pinned gemini-3.8-flash Grounded Brief<br/>Aikido Security Gate"]

  S -->|"Pack + Sender Confirm"| P
  P -->|"Offline QR / #PGN1: URL Fragment / 2s ggwave Chirp"| R
  P -->|"1-Bar 42-char GSM-7 SMS / Aid-Point Relay"| H
```

- **Zero-Cloud Emergency Path:** Both the Sender (MacBook Air M2 running `Qwen3.5-2B` GGUF locally) and the Receiver (Airplane-Mode PWA with zero AI and zero network calls) work 100% offline.
- **Fragment-Only Room QR Privacy:** Sharing `https://pigeon-receiver.vercel.app/r#PGN1:...` places all 23 bytes strictly inside the URL `#fragment`, which browsers never transmit in HTTP requests or server logs.
- **5-Partner Blackout Line Outside the Outage:**
  1. **Distil Labs (`distil 0.43.0`):** Synthetic data generation, teacher evaluation, and LoRA distillation (`Qwen3.5-2B` & `Qwen3.5-0.8B`).
  2. **ClickHouse (`chDB 4.5.1`):** Embedded 3-table dedup-safe store (`packets` immutable insert-if-absent, `packet_status` monotonic `ReplacingMergeTree(updated_at)` so late duplicates never reset `dispatched` back to `open`, `arrivals` append-only log with `uniqExact(packet_hash)`).
  3. **Vonage (`Messages API` + `Verify v2`):** Inbound SMS webhook verified via HS256 JWT + raw-body SHA-256 `payload_hash`; allowlisted responder 2FA unlocks exact floor & GPS and triggers optional localized ACK SMS.
  4. **Google Gemini (`google-genai`, live-pinned `gemini-3.8-flash`):** Verified against `client.models.list()` (never `gemini-2.5-flash`). Consumes only redacted coarse-grid rows (zero raw text, phone numbers, exact GPS, or exact floor) and passes a hard Python grounding gate verifying every cited 64-char `packet_hash` without ever modifying a packet record.
  5. **Aikido Security:** Static code, dependency, and full-git-history secret scanning (`deploy/run_aikido.sh` + GitHub App), tracked in [`SECURITY.md`](./SECURITY.md).

---

## 2. Frozen Wire Contract & Cross-Verification

Full bit specification lives in [`SPEC.md`](./SPEC.md).

### Verified Golden Vector — Olena (Floor 4, Card A: *Pen empty*)
```text
Header  (bytes  0..9) : 14 00 18 61 CA 9A F8 89 79 28
Payload (bytes 10..20): D3 00 00 02 02 00 02 03 01 0C 23
CRC-16  (bytes 21..22): 75 85
Full Hex (23 bytes)   : 14001861CA9AF8897928D300000202000203010C237585
SMS / QR (42 chars)   : PGN1:2G01GREAKBW8JY98TC0000G20010608C4DTRA
SHA-256 packet_hash   : 9307d1859234913bbc3b3fa34b15c1336a4dc78d7a2365513580c3878d437bbe
Triage Score          : 50202 (urgency=3, insulin=critical, medication=critical, lift=broken & floor=4, infant=yes)
```

### Automated Test & Cross-Verification Matrix

| Component | Scope | Verified Result |
| :--- | :--- | :---: |
| **TypeScript Canonical Codec (`codec/ts/`)** | `PacketV1` BigInt pack/unpack, CRC-16, Crockford Base32, tamper refusal | **14 / 14 passed** |
| **TS ↔ Python Wire Interop (`codec/golden_vectors.json` ↔ `hub/codec.py`)** | Bit-exact unpack parity across all generated golden vectors | **200 / 200 passed** |
| **Zero-AI 5-Language Renderer (`render/`)** | `de`, `en`, `uk`, `tr`, `ar`, safe clinical phrasing, Ukrainian floor note | **6 / 6 passed** |
| **Eval & Data Purification (`eval/`)** | Deterministic scorer (`fixes_needed`), clinical audit, leakage quarantine | **9 / 9 passed** |
| **5-Partner Hub (`hub/tests/`)** | Codec, chDB dedup + status preservation, Vonage HS256 + Verify v2, Gemini grounding gate | **16 / 16 passed** |
| **Live End-to-End Hub Smoke (`hub/tests/e2e_live_smoke.py`)** | Audio + signed Vonage SMS + QR dedup (`uniqExact=1/3`) + live `gemini-3.8-flash` grounded brief | **PASS (`7.79 s`)** |

---

## 3. Measured Results — Set A Dev / Selection (`n = 171`)

All measurements below come verbatim from [`distil/RUNLOG.md`](./distil/RUNLOG.md) and [`distil/causal_r2_vs_r3_report.json`](./distil/causal_r2_vs_r3_report.json). All offline GGUF models were evaluated on GX10 CUDA with `llama.cpp b12774` (`--ctx-size 4096`, `enable_thinking: false`).

### 3.1 Model Comparison on Set A (`n = 171`, deterministic 39-field scorer)

| Model / Baseline | Runtime | Valid JSON | Boxes She Must Fix (↓) | Complete Reports (↑) | Strict Safety (↑) | Critical Recall (↑) | `not_said` / msg (↓) | Latency `p50` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Empty Form (0-AI baseline)** | Offline | — | `8.187` | — | — | — | — | — |
| **Keyword Rules (`eval/baselines/keyword_rules.py`)** | Offline CPU | `171/171 (100.0%)` | `4.953` | `1/171 (0.58%)` | `54/171 (31.6%)` | `34/122 (27.9%)` | — | `<1 ms` |
| **Cloud Gemini (`gemini-3.8-flash`, R1 prompt)** | Cloud API | `165/171 (96.5%)` | `2.819` | `48/171 (28.1%)` | `103/171 (60.2%)` | `89/122 (73.0%)` | `0.480` | `8.76 s` |
| **Cloud Teacher (`zai.glm-5.3-low-thinking`, DS2 R2a)** | Cloud API | `171/171 (100.0%)` | `1.684` | `37/171 (21.6%)` | `104/171 (60.8%)` | `105/122 (86.1%)` | `0.637` | Cloud |
| **Cloud Teacher (`zai.glm-5.3-low-thinking`, DS2 R2b)** | Cloud API | `169/171 (98.8%)` | `2.094` | `37/171 (21.6%)` | `101/171 (59.1%)` | `104/122 (85.2%)` | — | Cloud |
| **Pigeon R1b (`Qwen3.5-0.8B`, `Q8_0`, 775 MB)** | Offline GGUF | `171/171 (100.0%)` | `1.860` | `29/171 (17.0%)` | `108/171 (63.16%)` | `95/122 (77.9%)` | `0.345` | `304 ms` |
| **Pigeon R1a (`Qwen3.5-2B`, `Q4_K_M`, 1.2 GB)** | Offline GGUF | `171/171 (100.0%)` | `1.830` | `32/171 (18.7%)` | `108/171 (63.16%)` | `96/122 (78.69%)` | `0.363` | `447 ms` |
| **Pigeon R3 Control (`Qwen3.5-2B`, `Q4_K_M`, 1.2 GB)** | Offline GGUF | `171/171 (100.0%)` | `1.713` | `35/171 (20.5%)` | `110/171 (64.33%)` | `100/122 (81.97%)` | `0.316` | `448 ms` |
| **Pigeon R2 Aimed (`Qwen3.5-2B`, `Q4_K_M`, 1.2 GB)** | Offline GGUF | `171/171 (100.0%)` | `1.766` | `37/171 (21.6%)` | `111/171 (64.91%)` | **`104/122 (85.25%)`** | — | `453 ms` |
| **Pigeon R2 Aimed (`Qwen3.5-2B`, `Q8_0`, 1.9 GB)** | Offline GGUF | **`171/171 (100.0%)`** | **`1.649`** | **`41/171 (24.0%)`** | **`115/171 (67.25%)`** | `103/122 (84.4%)` | **`0.310`** | `604 ms` |

- **Distil Fine-Tuning Lift (`llm-as-a-judge` on Set A):**
  - `Qwen3.5-2B`: Untrained Base `0.0526` → R1a Tuned `0.5591` (**>10.6× lift**); R2 Aimed Base `0.0556` → Tuned `0.5678` (highest `ref_free = 0.7854`, highest `binary = 0.1696`).
  - `Qwen3.5-0.8B`: Untrained Base `0.0018` → R1b Tuned `0.5187` (**295× lift**; `ref_free`: `0.0041` → `0.7205`).
- **Offline `R2 Q8_0` vs. Cloud Teacher `GLM-5.3`:** Beats the cloud teacher on `boxes_she_must_fix` (`1.649` vs. `1.684`), `complete_reports` (`24.0%` vs. `21.6%`), and `strict_safety` (`67.25%` vs. `60.8%`, `+6.4 pp`), with `0.310` `not_said` hallucinations per message.

### 3.2 Controlled Causal Experiment — R2-Aimed vs. R3-Random (`Qwen3.5-2B`, `Q4_K_M`, Exact `2,133` Rows)

Prompt, schema, model architecture, and training row count (`1,533 R1 + 600 = 2,133`) were held strictly identical. R2 aimed its 600 top-up rows at R1a's measured weak slices (`tr`, `uk`, `elderly_frail`, rare keys, critical recall); R3 added 600 unguided random rows.

| Metric / Targeted Slice | R1a (`1,533` rows) | R3 Random (`2,133` rows) | R2 Aimed (`2,133` rows) | Causal Finding |
| :--- | :---: | :---: | :---: | :--- |
| **Complete Reports (`n = 171`)** | `32/171 (18.7%)` | `35/171 (20.5%)` | **`37/171 (21.6%)`** | Ties cloud teacher (`37/171`); McNemar vs R1a `p = 0.125`, vs R3 `p = 0.754` |
| **Strict Safety (`n = 171`)** | `108/171 (63.16%)` | `110/171 (64.33%)` | **`111/171 (64.91%)`** | Highest strict safety among `Q4_K_M` runs |
| **Critical Need Recall (`n = 122`)** | `96/122 (78.69%)` | `100/122 (81.97%)` | **`104/122 (85.25%)`** | **`+6.56 pp`** over R1a, **`+3.28 pp`** over R3 Random |
| **`elderly_frail` Misses (↓)** | `14` | `16` *(worsened)* | **`10`** | **`-29%`** vs R1a, **`-38%`** vs R3 Random |
| **Turkish (`tr`, `n = 64`) Crit Recall / Complete** | `21/30` · `9/64 (14.06%)` | `25/30` · `11/64 (17.19%)` | **`26/30` · `12/64 (18.75%)`** | **`+16.7 pp`** Turkish critical recall over R1a |
| **Ukrainian (`uk`, `n = 31`) Fixes / Safety / Complete** | `1.677` · `64.52%` · `5/31` | `1.677` · `64.52%` · `2/31` *(regressed)* | **`1.516` · `67.74%` · `5/31`** | R3 regressed `uk` complete to `6.45%`; R2 cut `uk` fixes & raised safety |

---

## 4. Sealed Evaluation Discipline

Model selection and the causal R2 vs. R3 comparison above were performed strictly on **Set A (`n = 171`)** with deterministic leakage checks (`eval/check_leakage.py` verified `0` leakage across all datasets, and caught/blocked a synthetic cross-script Olena insulin clone during R3 generation).

- **Suite D (`eval/suite_d_sealed.jsonl` — 40 clinical traps, 8 traps × 5 languages):** **100% SEALED** until the final Sunday morning sweep.
  - Frozen SHA-256: `eac1295b887c8b42bfd6ad0d905e92866ae9a862fb362af33f21cc3c64461dd5`
- **Venue Set B (human-written blackout messages collected at BIG BERLIN HACK 2026):** **100% SEALED** until blind adjudication and the single final evaluation sweep before code freeze.

---

## 5. Quick Start (Local Demo & Verification)

### 5.1 One-Command Stage Demo Launcher (8 GB M2 Air Safe)
```bash
# Start offline Sender preview (127.0.0.1:5173) + print memory-safe llama-server command
./deploy/start_demo.sh

# Also start the 5-Partner FastAPI Dispatch Hub (127.0.0.1:8000, single-worker chDB)
./deploy/start_demo.sh --with-hub

# Stop all tracked services cleanly (zero orphan processes)
./deploy/stop_demo.sh
```

### 5.2 Run Local `llama-server` (`llama.cpp b12774`, 8 GB M2 Air)
```bash
llama-server -m models/r2-qwen35-2b-Q8_0.gguf \
  --host 127.0.0.1 --port 8080 --ctx-size 4096 \
  --cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on --parallel 1 \
  --n-gpu-layers 99 --jinja --chat-template-kwargs '{"enable_thinking":false}'
```

### 5.3 Run the 5-Partner Dispatch Hub & Test Suite
```bash
# Configure environment (copy placeholders; never commit .env)
cp .env.example .env

# Run unit + integration tests (includes 200/200 TS↔Python golden vectors)
PYTHONPATH=. ./hub/.venv/bin/pytest -v hub/tests

# Run live E2E smoke (chDB + Vonage HS256 + Verify v2 + live gemini-3.8-flash)
PYTHONPATH=. ./hub/.venv/bin/python hub/tests/e2e_live_smoke.py

# Start single-worker Hub directly
HUB_ALLOW_DEV_INGEST=true HUB_ALLOW_DEV_VERIFY=true VONAGE_RESPONDER_ALLOWLIST=+491700000000 \
  ./hub/.venv/bin/uvicorn hub.main:app --host 127.0.0.1 --port 8000 --workers 1
```

### 5.4 Build & Deploy Zero-AI Receiver PWA + Aikido Security Scan
```bash
# Build & deploy static Receiver PWA to Vercel (with strict CSP & no-referrer headers)
./deploy/deploy_receiver.sh

# Run Aikido local security scan (0 Critical / 0 High release gate)
./deploy/run_aikido.sh
```

---

## 6. Repository Map & Frozen Docs

| Path | Role |
| :--- | :--- |
| [`PIGEON_PERFECTED.md`](./PIGEON_PERFECTED.md) | v3.0 master plan, 5-minute run-of-show, 4 slides, 1:55 video shot list, Q&A |
| [`SPEC.md`](./SPEC.md) | Frozen 23-byte `PacketV1` bit layout, extraction schema, UI & 5-partner specs |
| [`EVAL.md`](./EVAL.md) | Distil config, `fixes_needed` scoring, Suite D / Set B sealing protocol |
| [`SECURITY.md`](./SECURITY.md) | Security boundaries (fragment privacy, HS256 webhook, Verify v2, Gemini grounding gate, Aikido log) |
| `codec/` & `render/` | Canonical TypeScript `PacketV1` codec (`200` golden vectors) & 5-language zero-AI renderer |
| `sender/` & `receiver/` | Offline Sender UI (Streaming Form, 23-Square Band, Diff Theatre) & Zero-AI Offline Receiver PWA |
| `hub/` & `deploy/` | Single-worker FastAPI + `chDB` + Vonage + live `gemini-3.8-flash` Hub, Vercel & Aikido scripts |
| `distil/` & `eval/` | Distil Labs datasets/configs, `RUNLOG.md`, deterministic purifier, leakage gate, scorer |
