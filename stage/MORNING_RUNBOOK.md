# PIGEON — Sunday Morning Executive Runbook (`06:30 CET → 13:30 CET`)

> **Event:** BIG BERLIN HACK 2026 · Sun 29 Nov 2026  
> **Milestones:** Morning Wake `06:30` · Hard Code Freeze `10:30` · Target Submit `13:30` (Hard `14:00`) · Finals `15:30`  
> **Repo Visibility Rule:** `TheWingTheWong/pigeon` is **PRIVATE** — **DO NOT flip public until explicitly commanded.**

---

## 1. Morning Status Snapshot (at `06:30 CET`)

### Ready & Verified Services
- **Zero-AI Offline Receiver PWA:** Live at [`https://pigeon-receiver.vercel.app`](https://pigeon-receiver.vercel.app) (`193.80 KB` gzipped, CacheFirst SW, strict CSP/HSTS/`Referrer-Policy: no-referrer` live-verified).
  - Instant room-QR test link (zero bytes sent to server): [`https://pigeon-receiver.vercel.app/r#PGN1:2G01GREAKBW8JY98TC0000G20010608C4DTRA`](https://pigeon-receiver.vercel.app/r#PGN1:2G01GREAKBW8JY98TC0000G20010608C4DTRA)
- **Locked Stage Winner (`models/LOCKED_STAGE_WINNER.gguf -> r5b-qwen35-4b-Q4_K_M.gguf`, SHA-256 `54eacaae...`):** Verified on this exact 8 GB M2 Air at **`33/33 (100%)` strict safety · `0` hallucinations · `1.000` boxes · `11/11` exact 0-diff on *Sugar low* · `p50 3.15 s / p95 3.28 s`** (`+720 MiB` RAM margin over `Q6_K`, which also passed M2 Air Gate #2 at `33/33`, `0` hallucinations, `p50 3.79 s / p95 4.53 s` and sits verified alongside it in `models/r5b-qwen35-4b-Q6_K.gguf`). `stage/stage_space_results.sha256` = `78306d4e...`.
- **Stage Launcher (`deploy/start_demo.sh` & `deploy/stop_demo.sh`):** Auto-resolves `models/LOCKED_STAGE_WINNER.gguf` first (then `r4*Q8_0* → r2*Q8_0*`), prints GGUF size + SHA-256 prefix, handles port `5173 → 5190+` fallback, tracks PIDs in `state/pids/`.
- **5-Partner Dispatch Hub (`hub/`):** Strict `script-src 'self'` CSP, **0 XSS sinks** repo-wide, **0 CVEs** across all 52 Python packages (OSV.dev) and all 4 JS/TS lockfiles (`npm audit`), `16/16` Hub tests + live `gemini-3.8-flash` E2E smoke green.
- **Sealed Integrity:** `eval/suite_d_sealed.jsonl` (`40` clinical traps, SHA-256 `eac1295b887c8b42bfd6ad0d905e92866ae9a862fb362af33f21cc3c64461dd5`) is **100% untouched**.

### Overnight Frontier Benchmark Summary (`eval/frontier_set_a/summary_matrix.json`, Set A `n = 171`)
- **`R5b 4B Q6_K` (Offline):** `1.485` boxes to fix · `48/171 (28.07%)` complete · **`127/171 (74.27%)` strict safety** · `113/122 (92.62%)` crit recall · `0.281` invented/msg · `1.12 s` p50 (GX10).
- **`R5b 4B Q4_K_M` (Offline):** `1.532` boxes · `45/171 (26.32%)` complete · **`125/171 (73.10%)` strict safety** · `113/122 (92.62%)` crit recall · `0.93 s` p50 (GX10).
- **10/10 Significant Frontier Wins:** Both `R5b 4B Q6_K` and `R5b 4B Q4_K_M` statistically significantly beat **all 5 live Google Gemini models** (`gemini-4-neon`, `gemini-4-hydrogen`, `gemini-4-carbon`, `gemini-4-argon`, `gemini-3.8-flash`) on **both** `complete_reports` and `strict_safety` (McNemar `p < 0.05` on all 10 tests; `R5b Q6_K` vs `gemini-4-neon`: **`18–1` complete `p = 0.00008`**, **`31–6` safety `p = 0.00004`**), AND beat Cloud Teacher `GLM-5.3` on strict safety (`35–12`, `p = 0.00109`).
- **Tiny `774 MiB` Challenger `R4c 0.8B Q8_0` (`292 ms` p50, `46×` faster than `gemini-4-neon`):** `1.696` boxes · `39/171 (22.81%)` complete · `117/171 (68.42%)` strict safety — statistically significantly beats `gemini-4-neon` (`27–12`, `p = 0.0237`), `gemini-4-carbon` (`30–13`, `p = 0.0137`), and `gemini-4-argon` (`36–13`, `p = 0.0014`) on strict safety!

---

## 2. Chronological Sunday Checklist (`06:30 → 13:30 CET`)

### `06:30–06:45` · Partner Credentials (Vonage) + Aikido Release Gate
1. Create `.env` from `.env.example` and populate Vonage credentials (`VONAGE_SIGNATURE_SECRET`, `VONAGE_API_KEY`, `VONAGE_API_SECRET`, `VONAGE_SMS_FROM`, `VONAGE_RESPONDER_ALLOWLIST`):
   ```bash
   cp -n .env.example .env
   # Edit .env with Vonage secrets (never commit .env!)
   ```
2. Run live Hub E2E verification (`chDB` dedup + HS256 webhook + Verify v2 + live `gemini-3.8-flash` grounding gate):
   ```bash
   PYTHONPATH=. ./hub/.venv/bin/pytest -v hub/tests/test_codec.py hub/tests/test_db.py hub/tests/test_gemini_brief.py hub/tests/test_vonage_and_api.py
   PYTHONPATH=. ./hub/.venv/bin/python hub/tests/e2e_live_smoke.py
   ```
3. Verify **Aikido GitHub App** on `TheWingTheWong/pigeon` (or run `./deploy/run_aikido.sh` with `AIKIDO_API_KEY`), confirm `0 Critical / 0 High`, and record the commit hash + date in `SECURITY.md` §3.

### `06:45–07:00` · 10-Min Native Ukrainian Check on `stage/space.jsonl`
1. Ask a native Ukrainian speaker at the venue to sanity-check the 3 Olena condition cards in `stage/space.jsonl` (*Pen empty · Pen full · Sugar low*, `немовля`).
2. **Only if any Ukrainian text is edited:** re-run `eval/run_stage_space.py` on the M2 Air against `models/LOCKED_STAGE_WINNER.gguf` + Base GGUF to refresh `stage/stage_space_results.jsonl` and `stage/stage_space_results.sha256`, then rebuild `sender/`.

### `07:00–08:30` · Venue Set B Import, Blind Adjudication & Freeze
1. Export Google Forms responses CSV to `venue/venue_forms.csv`.
2. Import, run leakage check (auto-detects latest `R5 → R4 → R2` train corpus), and inspect `venue/ADJUDICATION.md`:
   ```bash
   python3 eval/import_venue_set_b.py --csv venue/venue_forms.csv
   ```
3. Complete blind adjudication on any flagged rows, then freeze `venue/venue_test.jsonl` + `venue/SET_B.sha256`:
   ```bash
   python3 eval/import_venue_set_b.py --csv venue/venue_forms.csv --freeze
   (cd venue && shasum -a 256 -c SET_B.sha256)
   ```

### `09:30–10:15` · ONE-SHOT Sealed Evaluation Sweep (Suite D + Set B)
1. **Stop all running demo processes** (mandatory on 8 GB M2 Air so `pgrep -x llama-server` is `0`):
   ```bash
   ./deploy/stop_demo.sh
   pgrep -x llama-server || echo "OK: 0 llama-server processes running"
   ```
2. **Verify cryptographic seals before touching either dataset:**
   ```bash
   (cd eval && shasum -a 256 -c SUITE_D.sha256)
   (cd venue && shasum -a 256 -c SET_B.sha256)
   ```
3. **Run the single sealed sweep** (auto-picks `models/LOCKED_STAGE_WINNER.gguf`, `models/r4c-qwen35-0.8b-Q8_0.gguf`, and evaluates both `gemini-3.8-flash` + `gemini-4-neon` with `--schema`; writes `eval/scoreboard_final.json` & `sender/src/scoreboard.json`):
   ```bash
   python3 eval/run_final_sweep.py \
     --set-b venue/venue_test.jsonl \
     --set-b-sha venue/SET_B.sha256 \
     --gemini-model gemini-3.8-flash \
     --gemini-frontier-model gemini-4-neon
   ```
   *(If Set B has `< 5` rows or wasn't collected, omit `--set-b` / `--set-b-sha` to sweep sealed Suite D cleanly; add `--teacher-preds-suite-d` / `--teacher-preds-set-b` if Distil teacher preds were captured.)*
4. **Rebuild `sender/` so Slide S2 embeds the real sealed numbers from `sender/src/scoreboard.json`:**
   ```bash
   npm --prefix sender run build
   ```
5. **Update `README.md`** with the exact final sealed Suite D & Set B results from `eval/scoreboard_final.json` (verify zero placeholder brackets remain!).

### `10:30 CET` · Hard Code Freeze & Release Tag
```bash
git status
# Commit final sealed scoreboard, sender/src/scoreboard.json, README.md, SECURITY.md
git tag -a v1.0-demo -m "BIG BERLIN HACK 2026 frozen demo"
```

### `10:30–13:30` · Stage Stack, Airplane-Mode Verification, Video & Rehearsals
1. Start the stage stack (offline Sender preview + single-server `llama-server` + optional Hub):
   ```bash
   ./deploy/start_demo.sh --with-hub
   # Launch the printed single-server llama-server command in a dedicated terminal tab:
   llama-server -m models/LOCKED_STAGE_WINNER.gguf \
     --host 127.0.0.1 --port 8080 --ctx-size 4096 \
     --cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on --parallel 1 \
     --n-gpu-layers 99 --jinja --chat-template-kwargs '{"enable_thinking":false}'
   ```
2. **Physical Handoff Check (Wi-Fi OFF on MacBook Air, Airplane Mode ON on Android Receiver):**
   - Scan offline QR from Sender (`http://127.0.0.1:5173`) → verify German rescue card + matching 23-square emerald seal.
   - Test room QR (`https://pigeon-receiver.vercel.app/r#PGN1:...`) on a connected phone → confirm instant browser-language render.
   - Tap any Base32 symbol on Receiver → confirm crimson CRC refusal (`Prüfsumme falsch. Nicht verwenden.`).
3. **Film & assemble `1:55` video** (`10:30–12:00`, check `ffprobe ≤ 118 s`, burnt-in captions, real 2 s chirp).
4. **Hall check + 3 stopwatch rehearsals** (`12:00–13:15`) → **Submit by `13:30 CET`** (Hard deadline `14:00`).

---

## 3. Stage Choreography & Fallback Reference

### Exact Keyboard Hotkeys (`StageSlides.tsx` & `TransmitPanel.tsx`)
| Key | Action |
| :--- | :--- |
| **`1` · `2` · `3` · `4`** | Jump directly to Slide **S1** (*When power and signal die.*), **S2** (*Boxes she must fix.*), **S3** (*How it reaches a rescuer.*), or **S4** (23-Square Band alone) |
| **`←` / `→`** | Step previous / next slide |
| **`Space`** *(on Slide S4)* | Play the 2-second `ggwave` audio chirp into silence |
| **`Esc`** | Exit Slides back to the live offline Sender app (also closes full-screen Room QR modal) |

### Organizer-Compliant Stage Rules (Strict)
- **Zero exclamation marks**, zero business/market/pilot pitch, zero slogans, plain calm short sentences.
- **Strictly 3 numbers spoken on stage:** `23 bytes`, the Base `boxes she must fix` score, and the Pigeon `boxes she must fix` score (read from Slide S2 after the 09:30 sweep).
- **One anchoring line (right after judge reads German phone):** *"Nobody translated that. The German was written by a person, before the blackout. The model only chose the boxes."*

### Single-Server `DiffTheatre` SHA-256 Fallback (8 GB M2 Air Safety)
- On the 8 GB M2 Air, run **only ONE** `llama-server` on `:8080` (`models/LOCKED_STAGE_WINNER.gguf`, with Chrome & IDE closed, Safari for stage).
- When flipping **`Fine-tune: OFF`** in `DiffTheatre`, if live Base server `:8081` is intentionally offline, `sender/src/stageFallback.ts` automatically loads the real pre-measured M2 Air Base output for the exact judge-picked `(card, floor)` from `stage/stage_space_results.jsonl`, tagged with the 8-char SHA-256 prefix from `stage/stage_space_results.sha256`.
- **Pre-registered Sugar-Low Rule:** If Base happens to have `0` errors on the judge's first pick, click Card C (*Sugar low*) on the same floor to show Base dangerously requesting insulin for low blood sugar while Pigeon leaves insulin blank and flags follow-up.
