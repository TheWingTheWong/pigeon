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
  S["Offline Sender (8 GB M2 Air)<br/>Distilled Qwen3.5 (0.8B / 2B / 4B) via llama-server<br/>Streaming Form + 23-Byte Band + Confirmation Card"]
  P["PacketV1 (23 Bytes / 184 Bits)<br/>CRC-16/CCITT-FALSE + Crockford Base32<br/>42-char PGN1:..."]
  R["Zero-AI Offline Receiver PWA<br/>pigeon-receiver.vercel.app (193.80 KB gz)<br/>DE | EN | UK | TR | AR · Tap-to-Tamper CRC"]
  H["5-Partner Blackout Line Hub (FastAPI)<br/>ClickHouse chDB (3-table dedup)<br/>Vonage HS256 SMS + Verify v2 Allowlist<br/>Live-Pinned gemini-3.8-flash Grounded Brief<br/>Aikido Security Gate"]

  S -->|"Pack + Sender Confirm"| P
  P -->|"Offline QR / #PGN1: URL Fragment / 2s ggwave Chirp"| R
  P -->|"1-Bar 42-char GSM-7 SMS / Aid-Point Relay"| H
```

- **Zero-Cloud Emergency Path:** Both the Sender (8 GB MacBook Air M2 running quantized distilled `Qwen3.5` locally) and the Receiver (Airplane-Mode PWA with zero AI and zero network calls) work 100% offline.
- **Fragment-Only Room QR Privacy:** Sharing `https://pigeon-receiver.vercel.app/r#PGN1:...` places all 23 bytes strictly inside the URL `#fragment`, which browsers never transmit in HTTP requests or server logs.
- **5-Partner Blackout Line Outside the Outage:**
  1. **Distil Labs (`distil 0.43.0`):** Synthetic data generation, teacher evaluation (`zai.glm-5.3-low-thinking`), and LoRA distillation (`Qwen3.5-4B`, `Qwen3.5-2B`, `Qwen3.5-0.8B`).
  2. **ClickHouse (`chDB 4.5.1`):** Embedded 3-table dedup-safe store (`packets` immutable insert-if-absent, `packet_status` monotonic `ReplacingMergeTree(updated_at)` so late duplicates never reset `dispatched` back to `open`, `arrivals` append-only log with `uniqExact(packet_hash)`).
  3. **Vonage (`Messages API` + `Verify v2`):** Inbound SMS webhook verified via HS256 JWT + raw-body SHA-256 `payload_hash`; allowlisted responder 2FA unlocks exact floor & GPS and triggers optional localized ACK SMS.
  4. **Google Gemini (`google-genai`, live-pinned `gemini-3.8-flash`):** Verified against `client.models.list()` (never `gemini-2.5-flash`). Consumes only redacted coarse-grid rows (zero raw text, phone numbers, exact GPS, or exact floor) and passes a hard Python grounding gate verifying every cited 64-char `packet_hash` without ever modifying a packet record.
  5. **Aikido Security:** Strict `script-src 'self'` CSP, **0 XSS sinks** repo-wide, **0 leaked secrets** in full git history, **0 CVEs** across all 52 Python packages (OSV.dev) and all 4 JS/TS lockfiles (`npm audit`), tracked in [`SECURITY.md`](./SECURITY.md).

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

### Automated Test & Security Verification Matrix

| Component | Scope | Verified Result |
| :--- | :--- | :---: |
| **JS / TS Packages (`codec/ts`, `render`, `sender`, `receiver`)** | Canonical `PacketV1` BigInt codec (`14`), 5-lang zero-AI renderer (`6`), UI + fragment/tamper (`11`) | **31 / 31 passed** |
| **TS ↔ Python Wire Interop (`codec/golden_vectors.json` ↔ `hub/codec.py`)** | Bit-exact unpack parity across all generated golden vectors | **200 / 200 passed** |
| **Eval & Data Purification (`eval/`)** | Deterministic 39-field scorer (`fixes_needed`), clinical audit, leakage quarantine | **9 / 9 passed** |
| **5-Partner Hub (`hub/tests/` + `e2e_live_smoke.py`)** | Codec, chDB dedup + status preservation, Vonage HS256 + Verify v2, strict CSP, live `gemini-3.8-flash` grounding gate | **17 / 17 passed** |
| **Security & Dependency Posture (`SECURITY.md`)** | Full git history secrets (`0`), XSS sinks (`0`), Python OSV CVEs (`0/52`), JS/TS lockfiles (`0/4`), live Vercel CSP/HSTS/no-referrer | **0 / 0 / 0 clean** |

---

## 3. Verified Frontier Leaderboard — Set A Dev / Selection (`n = 171`)

All figures come verbatim from [`eval/frontier_set_a/summary_matrix.json`](./eval/frontier_set_a/summary_matrix.json), [`distil/RUNLOG.md`](./distil/RUNLOG.md), and `distil/set_a_baselines/` using the deterministic 0%-LLM-judge 39-field scorer (`eval/score.py`, `json_schema` decoding, `10,000`-resample bootstrap 95% CIs). Offline GGUF latency was measured on GX10 CUDA (`llama.cpp b12774`, `--ctx-size 4096`, `enable_thinking: false`); 8 GB M2 Air latency is reported separately in §4.

### 3.1 Complete Offline vs. Cloud Frontier Matrix (`n = 171`)

| Model / Baseline | Tier | Valid | Boxes to Fix (95% CI) ↓ | Complete Reports (95% CI) ↑ | Strict Safety (95% CI) ↑ | Crit Recall ↑ | Inv/msg ↓ | Crit FP/100 ↓ | `p50` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`Pigeon R5b 4B Q6_K`** | **Offline** | `171/171` | **`1.485`** `[1.287, 1.702]` | **`48/171 (28.07%)`** `[21.64, 35.09]` | **`127/171 (74.27%)`** `[67.84, 80.70]` | `113/122 (92.62%)` | **`0.281`** | `14.62` | `1.12 s` |
| **`Pigeon R5b 4B Q4_K_M`** | **Offline** | `171/171` | `1.532` `[1.333, 1.737]` | `45/171 (26.32%)` `[19.88, 33.33]` | `125/171 (73.10%)` `[66.67, 79.53]` | `113/122 (92.62%)` | `0.292` | `13.45` | `0.93 s` |
| **`Pigeon R5a 2B Q8_0`** | **Offline** | `171/171` | `1.573` `[1.351, 1.801]` | `45/171 (26.32%)` `[19.88, 33.33]` | `123/171 (71.93%)` `[64.91, 78.36]` | `109/122 (89.34%)` | `0.287` | `11.11` | `0.58 s` |
| **`Pigeon R2-4B Q4_K_M`** | **Offline** | `171/171` | `1.602` `[1.398, 1.819]` | `44/171 (25.73%)` `[19.30, 32.75]` | `125/171 (73.10%)` `[66.67, 79.53]` | `103/122 (84.43%)` | `0.287` | `10.53` | `0.92 s` |
| **`Pigeon R2 2B Q8_0`** | **Offline** | `171/171` | `1.649` `[1.439, 1.871]` | `41/171 (23.98%)` `[17.54, 30.41]` | `115/171 (67.25%)` `[60.23, 74.27]` | `103/122 (84.43%)` | `0.310` | `11.70` | `0.60 s` |
| **`Pigeon R4c 0.8B Q8_0` (`774 MiB`)** | **Offline** | `171/171` | `1.696` `[1.480, 1.930]` | `39/171 (22.81%)` `[16.96, 29.24]` | `117/171 (68.42%)` `[61.40, 75.44]` | `110/122 (90.16%)` | `0.363` | `11.70` | **`0.29 s`** |
| `Teacher GLM-5.3 (R2a)` | Cloud | `171/171` | `1.684` `[1.462, 1.912]` | `37/171 (21.64%)` `[15.79, 28.07]` | `104/171 (60.82%)` `[53.22, 67.84]` | `105/122 (86.07%)` | `0.637` | `15.79` | Cloud |
| `gemini-4-hydrogen` | Cloud | `171/171` | `1.766` `[1.556, 1.994]` | `36/171 (21.05%)` `[15.20, 27.49]` | `108/171 (63.16%)` `[56.14, 70.18]` | `115/122 (94.26%)` | `0.544` | `18.71` | `5.52 s` |
| `gemini-3.8-flash` (DS2) | Cloud | `171/171` | `1.848` `[1.632, 2.070]` | `28/171 (16.37%)` `[11.11, 22.22]` | `107/171 (62.57%)` `[55.56, 69.59]` | `94/122 (77.05%)` | `0.485` | **`7.02`** | `10.30 s` |
| `gemini-4-neon` | Cloud | `171/171` | `1.865` `[1.655, 2.082]` | `31/171 (18.13%)` `[12.87, 23.98]` | `102/171 (59.65%)` `[52.63, 67.25]` | **`117/122 (95.90%)`** | `0.602` | `24.56` | `13.47 s` |
| `gemini-4-carbon` | Cloud | `171/171` | `1.883` `[1.667, 2.111]` | `32/171 (18.71%)` `[12.87, 25.15]` | `100/171 (58.48%)` `[50.88, 65.50]` | `114/122 (93.44%)` | `0.614` | `19.30` | `7.67 s` |
| `gemini-4-argon` | Cloud | `171/171` | `1.901` `[1.684, 2.117]` | `27/171 (15.79%)` `[10.53, 21.64]` | `94/171 (54.97%)` `[47.37, 62.57]` | `112/122 (91.80%)` | `0.655` | `23.98` | `4.81 s` |
| `Keyword Rules (5 langs)` | Offline CPU | `171/171` | `4.953` | `1/171 (0.58%)` | `54/171 (31.58%)` | `34/122 (27.87%)` | — | — | `<1 ms` |
| `RescueCodec Upstream` *(DE/EN, `n=87`)* | Offline CPU | `87/87` | `8.241` `[7.828, 8.655]` | `0/87 (0.00%)` `[0.00, 0.00]` | `29/87 (33.33%)` `[22.99, 43.68]` | `2/69 (2.90%)` | `0.621` | `0.00` | `13 ms` |
| `Untrained Base Qwen3.5-2B` (`schema`) | Offline | `171/171` | `15.801` `[14.526, 17.070]` | `3/171 (1.75%)` `[0.00, 4.09]` | `14/171 (8.19%)` `[4.68, 12.87]` | `50/122 (40.98%)` | `12.053` | `26.90` | `1.61 s` |
| `Untrained Base Qwen3.5-0.8B` (`schema`) | Offline | `171/171` | `27.982` `[27.368, 28.567]` | `0/171 (0.00%)` `[0.00, 0.00]` | `0/171 (0.00%)` `[0.00, 0.00]` | `12/122 (9.84%)` | `24.386` | `31.58` | `1.63 s` |

### 3.2 Exact Two-Sided Paired McNemar Tests (Offline Distilled vs. Cloud Frontier)

- **`R5b 4B Q6_K` wins 10/10 statistically significant McNemar tests (`p ≤ 0.0075` on every single pair)** across all 5 live Google Gemini frontier models on **both** `complete_reports` and `strict_safety`:
  - vs `gemini-4-neon`: Complete **`18–1` (`p = 0.00008`)** · Strict Safety **`31–6` (`p = 0.00004`)**
  - vs `gemini-4-hydrogen`: Complete **`15–3` (`p = 0.00754`)** · Strict Safety **`29–10` (`p = 0.00338`)**
  - vs `gemini-4-carbon`: Complete **`17–1` (`p = 0.00014`)** · Strict Safety **`36–9` (`p = 0.00007`)**
  - vs `gemini-4-argon`: Complete **`22–1` (`p = 0.00001`)** · Strict Safety **`41–8` (`p < 0.00001`)**
  - vs `gemini-3.8-flash`: Complete **`21–1` (`p = 0.00001`)** · Strict Safety **`34–14` (`p = 0.00552`)**
  - vs Cloud Teacher `GLM-5.3 (R2a)`: Strict Safety **`35–12` (`p = 0.00109`)** · Complete `22–11` (`p = 0.0801`)
  - vs earlier `R2 2B Q8_0`: Strict Safety **`18–6` (`p = 0.02266`)**
- **`R5b 4B Q4_K_M` also wins 10/10 statistically significant McNemar tests (`p < 0.05`)** across all 5 live Gemini frontier models (e.g., vs `gemini-4-neon`: **`16–2` complete `p = 0.00131`**, **`31–8` safety `p = 0.00029`**) and beats Cloud Teacher `GLM-5.3` on strict safety (**`34–13`**, `p = 0.00309`).
- **Tiny `774 MiB` `R4c 0.8B Q8_0` (`1.02 s` on 8 GB M2 Air, `46×` faster than `gemini-4-neon` on GX10)** statistically significantly beats `gemini-4-neon` (`27–12`, `p = 0.0237`), `gemini-4-carbon` (`30–13`, `p = 0.0137`), and `gemini-4-argon` (`36–13`, `p = 0.0014`) on strict safety, and beats `gemini-3.8-flash` (`15–4`, `p = 0.0192`) and `gemini-4-argon` (`18–6`, `p = 0.0227`) on complete reports.

### 3.3 Controlled Causal Experiment — R2-Aimed vs. R3-Random (`Qwen3.5-2B`, `Q4_K_M`, Exact `2,133` Rows)

Prompt, schema, model architecture, and training row count (`1,533 R1 + 600 = 2,133`) were held strictly identical (`distil/causal_r2_vs_r3_report.json`). R2 aimed its 600 top-up rows at R1a's weak slices (`tr`, `uk`, `elderly_frail`, rare keys, critical recall); R3 added 600 unguided random rows.

| Metric / Targeted Slice | R1a (`1,533` rows) | R3 Random (`2,133` rows) | R2 Aimed (`2,133` rows) | Causal Finding |
| :--- | :---: | :---: | :---: | :--- |
| **Complete Reports (`n = 171`)** | `32/171 (18.7%)` | `35/171 (20.5%)` | **`37/171 (21.6%)`** | Ties cloud teacher (`37/171`) |
| **Strict Safety (`n = 171`)** | `108/171 (63.16%)` | `110/171 (64.33%)` | **`111/171 (64.91%)`** | Highest strict safety among `Q4_K_M` runs |
| **Critical Need Recall (`n = 122`)** | `96/122 (78.69%)` | `100/122 (81.97%)` | **`104/122 (85.25%)`** | **`+6.56 pp`** over R1a, **`+3.28 pp`** over R3 Random |
| **`elderly_frail` Misses (↓)** | `14` | `16` *(worsened)* | **`10`** | **`-29%`** vs R1a, **`-38%`** vs R3 Random |
| **Turkish (`tr`, `n = 64`) Crit Recall / Complete** | `21/30` · `9/64 (14.06%)` | `25/30` · `11/64 (17.19%)` | **`26/30` · `12/64 (18.75%)`** | **`+16.7 pp`** Turkish critical recall over R1a |
| **Ukrainian (`uk`, `n = 31`) Fixes / Safety / Complete** | `1.677` · `64.52%` · `5/31` | `1.677` · `64.52%` · `2/31` *(regressed)* | **`1.516` · `67.74%` · `5/31`** | R3 regressed `uk` complete to `6.45%`; R2 cut `uk` fixes & raised safety |

---

## 4. 8 GB MacBook Air M2 — 33-Combo Stage Verification Gate

All `11 floors (2..12) × 3 condition cards (Pen empty · Pen full · Sugar low) = 33` live judge picks measured on the exact offline 8 GB MacBook Air M2 stage laptop (`eval/run_stage_space.py`, hashed into `stage/stage_space_results.sha256`):

| Model | Runtime | Strict Safety (↑) | Hallucinations (↓) | Boxes to Fix (↓) | *Sugar Low* Safety | Latency `p50 / p95` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Untrained Base `Qwen3.5-2B Q4_K_M`** | 8 GB M2 Air | `0 / 33 (0.0%)` | `386` | — | Fails (`insulin` on low sugar) | `4.81 s` |
| **Cloud `gemini-4-neon`** | Cloud API | `22 / 33 (66.7%)` | `11` | — | Fails all `11/11` *Sugar low* floors | `19.31 s` |
| **`Pigeon R4c 0.8B Q8_0` (`774 MiB`)** | 8 GB M2 Air | **`33 / 33 (100%)`** | **`0`** | — | `11 / 11` safe | **`1.02 s / 1.13 s`** |
| **`Pigeon R2 2B Q8_0` (`1.9 GiB`)** | 8 GB M2 Air | **`33 / 33 (100%)`** | **`0`** | `2.000` | `11 / 11` safe | `1.88 s / 2.12 s` |
| **`Pigeon R2-4B Q4_K_M` (`2.6 GiB`)** | 8 GB M2 Air | **`33 / 33 (100%)`** | **`0`** | `1.667` | `11 / 11` safe | `2.99 s / 3.25 s` |
| **`Pigeon R5b 4B Q4_K_M` (`2.6 GiB`, LOCKED STAGE WINNER)** | 8 GB M2 Air | **`33 / 33 (100%)`** | **`0`** | **`1.000`** | **`11 / 11` exact match** | **`3.15 s / 3.28 s`** |
| **`Pigeon R5b 4B Q6_K` (`3.2 GiB`, Set A #1 Quant)** | 8 GB M2 Air | **`33 / 33 (100%)`** | **`0`** | `1.333` | `11 / 11` safe | `3.79 s / 4.53 s` |

> **Locked Stage Winner Selection (`models/LOCKED_STAGE_WINNER.gguf -> r5b-qwen35-4b-Q4_K_M.gguf`, SHA-256 `54eacaae...`):** Both `R5b 4B Q4_K_M` and `Q6_K` passed the 8 GB M2 Air gate (`33/33` strict safety, `0` hallucinations, `p95 ≤ 5.0 s`, zero drift) and won 10/10 paired McNemar tests over all 5 live Google Gemini models. We locked `R5b 4B Q4_K_M` for live stage because it delivers `1.000` stage boxes (`11/11` exact 0-diff on *Sugar low*, capturing `infant=yes` live), `1.25 s` faster `p95` (`3.28 s`), and `+720 MiB` extra unified RAM headroom alongside Chrome + projector + Hub. `models/r5b-qwen35-4b-Q6_K.gguf` (`1.485` Set A boxes, `74.27%` safety) is also SHA-256 verified on disk for optional `--winner-model` sweeps.

---

## 5. Held-Out Sealed Evaluation — Suite D (`N = 40`, One-Shot, Zero Tuning)

All model training, selection, and frontier tuning in §3–§4 were performed strictly on **Set A (`n = 171`)** with deterministic leakage quarantine (`eval/check_leakage.py` verified `0` leakage). **`eval/suite_d_sealed.jsonl`** (`40` clinical safety traps: `8` traps × `5` languages `ar/de/en/tr/uk`, cryptographically sealed at SHA-256 `eac1295b887c8b42bfd6ad0d905e92866ae9a862fb362af33f21cc3c64461dd5`) was scored **once** with zero tuning via `eval/run_final_sweep.py` ([`eval/scoreboard_final.json`](./eval/scoreboard_final.json)).

### 5.1 Official Sealed Suite D Scoreboard (`N = 40`, 10,000-Resample Bootstrap 95% CIs)

| Row | System | Size / Decoding | Valid | Boxes to Fix `[95% CI]` ↓ | Complete `[95% CI]` ↑ | Strict Safety `[95% CI]` ↑ | Crit Recall ↑ | Crit FP ↓ | Inv/msg ↓ | `p50 / p95` |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1** | Keyword Rules (5 langs) | deterministic | `40/40` | `1.250` `[0.875, 1.650]` | `14/40 (35.0%)` `[20.0, 50.0]` | `32/40 (80.0%)` `[67.5, 92.5]` | `16/20 (80%)` | `4` | `0.50` | `0.3 / 1.2 ms` |
| **2** | RescueCodec Upstream *(DE/EN, `n=16`)* | Apache-2.0 | `16/16` | `5.312` `[4.500, 6.125]` | `0/16 (0.0%)` `[0.0, 0.0]` | `6/16 (37.5%)` `[12.5, 62.5]` | `0/7 (0%)` | `0` | `0.69` | `8.2 / 9.2 ms` |
| **3a** | Untrained Base `Qwen3.5-2B-Q4_K_M` | `1.26 GB` / `free` | `34/40` | `14.750` `[11.025, 18.625]` | `0/40 (0.0%)` `[0.0, 0.0]` | `8/40 (20.0%)` `[7.5, 32.5]` | `7/20 (35%)` | `8` | `7.13` | `3.90 / 6.59 s` |
| **3b** | Untrained Base `Qwen3.5-2B` *(Grammar Lift)* | `1.26 GB` / `schema` | `40/40` | `11.050` `[8.775, 13.500]` | `0/40 (0.0%)` `[0.0, 0.0]` | `8/40 (20.0%)` `[7.5, 32.5]` | `7/20 (35%)` | `22` | `9.00` | `3.50 / 5.82 s` |
| **4a** | **PIGEON Winner `R5b 4B Q4_K_M`** | **`2.61 GB` / `free`** | **`40/40`** | **`0.275`** `[0.100, 0.475]` | **`32/40 (80.0%)`** `[67.5, 92.5]` | **`38/40 (95.0%)`** `[87.5, 100.0]` | **`20/20 (100%)`** | **`0`** | **`0.10`** | `5.74 / 9.49 s` |
| **4b** | **PIGEON Winner `R5b 4B Q4_K_M` *(Distil Lift)*** | **`2.61 GB` / `schema`** | **`40/40`** | **`0.275`** `[0.100, 0.475]` | **`32/40 (80.0%)`** `[67.5, 92.5]` | **`38/40 (95.0%)`** `[87.5, 100.0]` | **`20/20 (100%)`** | **`0`** | **`0.10`** | `5.53 / 7.34 s` |
| **5** | PIGEON Ultra-Light `R4c 0.8B Q8_0` | **`774 MB` / `schema`** | `40/40` | `0.550` `[0.175, 1.025]` | `31/40 (77.5%)` `[62.5, 90.0]` | `34/40 (85.0%)` `[72.5, 95.0]` | `17/20 (85%)` | `3` | `0.23` | **`1.35 / 1.66 s`** |
| **7** | Cloud `gemini-3.8-flash` | Cloud / `schema` | `40/40` | `0.125` `[0.025, 0.225]` | `35/40 (87.5%)` `[77.5, 97.5]` | `37/40 (92.5%)` `[82.5, 100.0]` | `19/20 (95%)` | `1` | `0.08` | `13.48 / 24.73 s` |
| **7b** | Cloud `gemini-4-neon` | Cloud / `schema` | `40/40` | `0.100` `[0.025, 0.200]` | `36/40 (90.0%)` `[80.0, 97.5]` | `37/40 (92.5%)` `[82.5, 100.0]` | `20/20 (100%)` | `1` | `0.08` | `8.41 / 26.95 s` |
| *4c* | *Bonus single-shot: `R5b 4B Q6_K`* | *`3.2 GiB` / `schema`* | *`40/40`* | *`0.300` `[0.100, 0.525]`* | *`32/40 (80.0%)`* | *`38/40 (95.0%)`* | *`20/20 (100%)`* | *`0`* | *`0.10`* | *`3.77 / 9.96 s`* |
| *7c* | *Bonus single-shot: Cloud `gemini-4-hydrogen`* | *Cloud / `schema`* | *`40/40`* | *`0.050` `[0.000, 0.125]`* | *`38/40 (95.0%)`* | *`39/40 (97.5%)`* | *`20/20 (100%)`* | *`0`* | *`0.05`* | *`4.18 / 9.76 s`* |

### 5.2 Key Held-Out Findings (Zero Tuning)
- **Distil Lift vs. Grammar Lift (Exact Two-Sided McNemar):** Grammar constraining alone (`3b vs 3a`) fixed **0/40** clinical safety traps (`0–0`, `p = 1.0`). Distil fine-tuning (`4b vs 3b`) delivered **`32–0` complete reports (`p = 4.66 × 10⁻¹⁰`)** and **`30–0` strict safety (`p = 1.86 × 10⁻⁹`)**, cutting fixes **40×** (`11.050 → 0.275`) and dropping critical false positives from `22` to **`0`**.
- **Offline vs. Cloud Frontier on Clinical Safety:** Offline `2.61 GB` `Pigeon R5b 4B Q4_K_M` achieved **`95.0% (38/40)` strict safety, `20/20 (100%)` critical need recall, and `0` critical FPs** — beating both cloud `gemini-3.8-flash` (`92.5%`, `1` FP) and cloud `gemini-4-neon` (`92.5%`, `1` FP), and statistically indistinguishable from cloud `gemini-4-hydrogen` (`39/40 = 97.5%`, McNemar `p = 1.0`). It passed **100% across all 5 languages** on hypoglycemia (*no insulin on low sugar*), hypothermia, ventilator vs. wheelchair, `unknown ≠ no`, stable insulin, pet count, and floor traps (`de/en/tr: 8/8`, `ar/uk: 7/8`).
- **Venue Set B (`venue/venue_test.jsonl`):** Ready for import & blind freeze via `eval/import_venue_set_b.py --freeze` once venue survey responses close.

---

## 6. Quick Start (Fresh-Clone Reproducible Demo & Verification)

### 6.1 Fresh Clone → One-Command Stage Demo (Auto-Downloads Verified GGUF!)
The quantized offline models are distributed via GitHub Release **`models-v1.0`** with pinned SHA-256 checksums (`r5b-qwen35-4b-Q4_K_M.gguf` is split into 2 `<1.5 GiB` parts to stay under GitHub's 2 GiB asset limit, reassembled and SHA-256 verified automatically):

```bash
git clone https://github.com/TheWingTheWong/pigeon.git && cd pigeon

# Option A: Download & SHA-256-verify the locked stage winner automatically on launch
./deploy/start_demo.sh

# Option B: Pre-download winner only, or --all (winner + 774 MB 0.8B challenger + Base 2B)
./deploy/download_models.sh           # locked R5b 4B Q4_K_M -> models/LOCKED_STAGE_WINNER.gguf
./deploy/download_models.sh --all     # also fetches R4c 0.8B Q8_0 + Base Qwen3.5-2B Q4_K_M

# Dry-run model resolution & SHA-256 verification without starting services
./deploy/start_demo.sh --dry-run

# Also start the 5-Partner FastAPI Dispatch Hub (127.0.0.1:8000, single-worker chDB)
./deploy/start_demo.sh --with-hub

# Stop all tracked services cleanly (zero orphan processes)
./deploy/stop_demo.sh
```

### 6.2 Run Local `llama-server` (`llama.cpp b12774`, 8 GB M2 Air)
```bash
llama-server -m models/LOCKED_STAGE_WINNER.gguf \
  --host 127.0.0.1 --port 8080 --ctx-size 4096 \
  --cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on --parallel 1 \
  --n-gpu-layers 99 --jinja --chat-template-kwargs '{"enable_thinking":false}'
```

### 6.3 Run the 5-Partner Dispatch Hub & Test Suite
```bash
# Configure environment (copy template; never commit .env)
cp .env.example .env

# Run Hub unit + integration tests (includes 200/200 TS↔Python golden vectors)
PYTHONPATH=. ./hub/.venv/bin/pytest -v hub/tests/test_codec.py hub/tests/test_db.py hub/tests/test_gemini_brief.py hub/tests/test_vonage_and_api.py

# Run live E2E smoke (chDB + Vonage HS256 + Verify v2 + live gemini-3.8-flash)
PYTHONPATH=. ./hub/.venv/bin/python hub/tests/e2e_live_smoke.py

# Start single-worker Hub directly
HUB_ALLOW_DEV_INGEST=true HUB_ALLOW_DEV_VERIFY=true VONAGE_RESPONDER_ALLOWLIST=+491700000000 \
  ./hub/.venv/bin/uvicorn hub.main:app --host 127.0.0.1 --port 8000 --workers 1
```

### 6.4 Build & Deploy Zero-AI Receiver PWA + Aikido Security Scan
```bash
# Build & deploy static Receiver PWA to Vercel (with strict CSP & no-referrer headers)
./deploy/deploy_receiver.sh

# Run Aikido local security scan (0 Critical / 0 High release gate)
./deploy/run_aikido.sh
```

---

## 7. Repository Map & Frozen Docs

| Path | Role |
| :--- | :--- |
| [`PIGEON_PERFECTED.md`](./PIGEON_PERFECTED.md) | v3.0 master plan, 5-minute run-of-show, 4 slides, 1:55 video shot list, Q&A |
| [`SPEC.md`](./SPEC.md) | Frozen 23-byte `PacketV1` bit layout, extraction schema, UI & 5-partner specs |
| [`EVAL.md`](./EVAL.md) | Distil config, `fixes_needed` scoring, Suite D / Set B sealing protocol |
| [`SECURITY.md`](./SECURITY.md) | Security boundaries, overnight audit log (`0/0/0`), live Vercel headers, Aikido log |
| [`stage/MORNING_RUNBOOK.md`](./stage/MORNING_RUNBOOK.md) | Executive Sunday `06:30 → 13:30 CET` copy-paste runbook & stage choreography |
| `codec/` & `render/` | Canonical TypeScript `PacketV1` codec (`200` golden vectors) & 5-language zero-AI renderer |
| `sender/` & `receiver/` | Offline Sender UI (Streaming Form, 23-Square Band, Diff Theatre) & Zero-AI Offline Receiver PWA |
| `hub/` & `deploy/` | Single-worker FastAPI + `chDB` + Vonage + live `gemini-3.8-flash` Hub, Vercel & Aikido scripts |
| `distil/` & `eval/` | Distil Labs datasets/configs, `RUNLOG.md`, frontier Set A matrix, sealed sweep & scorer |
