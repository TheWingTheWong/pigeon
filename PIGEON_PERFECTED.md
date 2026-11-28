# PIGEON PERFECTED (v3.0 — Tri-AI Elevated Master Plan)

> **Event:** BIG BERLIN HACK 2026 · The Delta Campus, Berlin (Sat 28 Nov – Sun 29 Nov 2026)  
> **Clock:** Sat 28 Nov **22:20 CET** → Hard Code Freeze **Sun 10:30 CET** → Target Submit **Sun 13:30 CET** (Hard **14:00**) → Finals **15:30 CET**  
> **Track:** Distil Labs *"Going Offline"* (€2,500) → **€10,000 Grand Final** + Side Prizes (**Aikido €1,000**, **Vonage**, **ClickHouse**, **Google Gemini**, conditional **Gradium TTS**)  
> **Builder & Hardware:** Solo founder + 3 parallel AI coding agents · **MacBook Air M2 (8 GB, offline stage laptop)** + **Airplane-Mode Android Receiver PWA** + **ASUS Ascent GX10** *(128 GB build/merge/quant/eval factory — never on stage)*  
> **Elevated In Parallel On High Reasoning By:** **Gemini 4 Neon** + **Claude Opus** + **Codex GPT-6.2-Astra**  
> **Companion Frozen Docs:** [`SPEC.md`](./SPEC.md) *(Wire, Schema, Streaming Form/Band, Fragment QR, 5 Partners)* · [`EVAL.md`](./EVAL.md) *(Distil Plan, `fixes_needed`, 33-Combo Air Verification, Sealed Suite D + Set B)*

---

## 0. The Core v3.0 Elevation: What Changed vs. v2.0 & Why It Wins

v2.0 locked the engineering (23-byte `PacketV1` with `sender_lang`, 15 draft bugs fixed, GX10 pipeline, 5-partner Blackout Line). **v3.0 keeps 100% of that frozen core** and elevates Pigeon across all 5 championship levers — while strictly obeying the organizers' stage rules (**no business speech, demo-first, plain calm short sentences, zero exclamation marks, zero slogans, max 3 numbers on stage**).

### The Five Championship Levers for Pigeon

| # | Lever | Pigeon v3.0 Mechanism | What Changed vs. v2.0 & Why It Scores Higher |
| :-: | :--- | :--- | :--- |
| **1** | **Job only fine-tuning can do + visible base failure** | **Judge's 3-Card Deck + Read-Back Diff ("Diff Theatre") + `Boxes she must fix`:** On the judge's live pick (floor `2–12` + card: *Pen empty / Pen full / Sugar low*), toggling `Fine-tune: OFF` shows **Base vs. Pigeon side-by-side through the exact same zero-AI rescuer templates**, flagging red rows as **`not said`** (invented out of silence) or **`wrong / downgraded`** (e.g., Base asking for insulin when her sugar is low). Measured deterministically via **`boxes she must fix`** (39-field Hamming distance) alongside Complete Reports & Strict Safety. All `11 × 3 = 33` stage picks are pre-measured on the Air and hashed into the release tag (`stage/stage_space_results.jsonl`) — zero pre-scripting. | v2.0 buried base failures inside JSON or a queue-rank jump (`#1 → #14`) that required explaining the hub. v3.0 makes the medical failure legible from Row 20 in 2 seconds and proves honesty structurally (33/33 hashed on the stage laptop). |
| **2** | **Fresh framing that rewires how people see the problem** | **"Do the translation before the blackout — send the rescue state, not words."** Spoken once, right after the judge reads the phone: ***"Nobody translated that. The German was written by a person, before the blackout. The model only chose the boxes."*** | Cut the 42-second 1870 Paris monologue, slogans (*"distill the message"*, *"Kyiv has a schedule"*), and Brotli/GSM-7 lectures from the stage (moved to README & Q&A). One calm insight answers hallucination, translation quality, and "why AI" simultaneously. |
| **3** | **Real stakes everyone instantly feels** | One plain opening line grounded in Berlin's winter blackout, immediately handing control of Olena's household (*fictional scenario, real blackout*) to a judge in row 1 who picks her floor and her mother's condition. | Reaches live stakes in **12 seconds** instead of 55 seconds, with zero melodrama and zero wasted stage numbers. |
| **4** | **Living, visual way to see the AI think** | **The 23-Byte Band + The Streaming Form:** Across the charcoal (`#0E1012`) projector sits **The Band** (23 large byte squares: `00–09` slate device time/GPS, `10–20` amber/red model state, `21–22` emerald integrity seal). Above it sits **The Form** (39 fields; **outline = not said**, teal = no, amber = yes, red = critical). As `llama-server` streams real tokens (`stream: true`), each box ticks live and its Band square pulses — and **Urgency lights last** because `urgency` is literally the last key in our schema. The identical Band appears on the phone. | Replaced static debug hex and busy compression bars with ONE iconic, zero-clutter artifact that shows Row 20 exactly where AI extraction ends and deterministic binary decoding begins. |
| **5** | **3 proofs the audience controls & nobody can fake** | **P1 — Judge picks the emergency** (floor `2–12` + 1 of 3 cards: *Pen empty / Pen full / Sugar low*). **P2 — The whole room is the rescuer:** after the judge reads German on the Airplane-Mode phone, project one big QR (`https://<host>/r#PGN1:...`). Everyone in the auditorium scans on their **own phone** and sees the same 23 bytes open in **their own browser language** — the bytes sit in the URL fragment (`#...`), never sent to any server! **P3 — "Break it":** on the Airplane-Mode phone, the judge taps any single character of the code → CRC-16 catches every ≤5-bit change → Band turns red and refuses (`Prüfsumme falsch. Nicht verwenden.`). | Upgrades from 1 judge variable (floor) to **3 stacked physical proofs** — including turning the entire auditorium's phones into zero-AI multilingual rescuers in 20 seconds! |

### Smart Solo Trade That Pays for v3.0 (~90 Min Saved on Sunday Morning!)
- **Cut the 60-min Sunday Tap-Form A/B pilot** (which risked a noisy `n≈8` during peak crunch). Replace it with three fast, rock-solid data points: (1) **computed empty-form decisions** per Venue Set B message, (2) **measured `boxes she must fix` with Pigeon**, and (3) the **5-minute Stranger Test** (German-only volunteers filling a German form from Ukrainian/Arabic notes → ~0% without a translator).
- **Cut stage narration of gzip/brotli/GSM-7** (kept in app inspector, video, and Q&A).
- **Don't block R1 on 10 new seeds:** Fix the named seed contradictions immediately (22:20), launch R1 by ~23:45, and fold the 10 new seeds into R2!
- **Selection-vs-Seal Discipline (Fixed from v2.0):** Pick the winning model strictly on **Set A + Air runtime gate**; keep **BOTH Suite D (40 clinical traps) AND Venue Set B** 100% sealed until final scoring!

---

## 1. The 5-Minute Final Run-of-Show (Organizer-Compliant)

**Strict Compliance Check:**
- **Structure:** `1 line of problem (0:00–0:15)` → `live demo (0:15–2:30)` → `base vs fine-tuned proof + scoreboard (2:30–3:45)` → `1 line on how it reaches a rescuer (3:45–4:15)` → `done (4:15–4:30)` *(30 s buffer for live scan / applause)*.
- **Banned items on stage:** Zero business model, zero market size, zero pilot ask, zero 1870 monologue, zero slogans, zero hype words, **zero exclamation marks**.
- **EXACTLY 3 Numbers on Stage:** **`23 bytes`**, **`[B]`** *(base boxes to fix — or base %)*, **`[S]`** *(Pigeon boxes to fix — or Pigeon %)*. *(The judge's floor is their live input, never a claimed metric.)*

| Time | What I do | What's on screen | What I say |
| :--- | :--- | :--- | :--- |
| **0:00–0:15** | Stand calm beside laptop and Airplane-Mode phone. Wi-Fi visibly OFF in macOS menu bar. | **S1:** `Berlin. January. Power and signal gone.` | "Last January, part of Berlin lost power and phone signal for days. People walked to emergency points to explain what they needed. In German. Emergency apps try to send words. Pigeon sends the rescue state instead." |
| **0:15–0:45** | Switch to offline Sender stage view (`OFFLINE` badge). Turn to a judge in row 1. | Olena's Ukrainian frame (`Fictional household`) + floor stepper + 3 cards (*Pen empty · Pen full · Sugar low*). Empty Form above empty 23-square Band. | "This is Olena. She is fictional, the blackout is not. She writes in Ukrainian. Her mother is diabetic, the lift is broken, the baby is cold. This laptop is offline. Could you pick her floor, and pick one card for her mother." |
| **0:45–1:15** | Enter judge's floor and card. Click **Read**. Let the room watch the boxes tick live. | Tokens stream (`stream: true`). Form boxes tick one by one. Outlines stay empty. Band squares `10–20` light up. Urgency lights last. | "The local model fills in the form she cannot fill in herself. An outline means she did not say it. It does not guess. Urgency comes last, after every fact." |
| **1:15–1:30** | Point to Ukrainian Confirmation Card. Click **Confirm**. | Ukrainian confirmation card. Full 23-square Band + emerald seal + big QR. | "She reads the exact packet back in Ukrainian and taps once to confirm. These **23 bytes** are her whole message." |
| **1:30–2:00** | Hand Airplane-Mode Android phone to judge; scan QR (or play 2 s chirp if hall audio passed 10/10 gate). | Mirrored/held phone shows the same 23-square Band, green seal, and German rescue card (with judge's floor + Ukrainian floor-count note). | "This phone is in airplane mode and has no AI on it. Could you read it aloud." *(Judge reads German.)* "Nobody translated that. The German was written by a person, before the blackout. The model only chose the boxes." |
| **2:00–2:20** | Switch projector to full-screen room QR (`https://<host>/r#PGN1:...`). Pause while phones lift. | **Live View:** `Scan. You are the rescuer.` + giant QR + 23-square Band. | "You can all scan this right now. Your phone opens the same **23 bytes** in its own language. The packet stays in the link fragment and never touches a server." |
| **2:20–2:32** | Ask judge to tap any one character on the Airplane-Mode phone. | Phone Band turns red: `Prüfsumme falsch. Nicht verwenden.` | "Tap any single character." *(Judge taps.)* "The seal breaks and it refuses to show partial data." |
| **2:32–3:15** | Flip **`Fine-tune: OFF`** on laptop. Run the exact same prompt and input *(pre-registered rule: if Base has zero errors on judge's pick, also run Card C Sugar low on the same floor)*. | **Diff Theatre:** Side-by-side read-back cards (Base left vs. Pigeon right), red rows tagged `not said` or `wrong / downgraded`. | "Same laptop, same prompt, fine-tuning switched off. On the left is what the rescuer gets from the base model. On the right is Pigeon." *(Point to actual measured red row — e.g., on Sugar low: "It asks for insulin when her sugar is low. Insulin makes that worse." Or on `not said`: "She never said that. A rescuer would believe it.")* "With the base model, she has to fix these herself in the dark." |
| **3:15–3:45** | Click to measured scoreboard slide. | **S2:** `Boxes she must fix.` Three clean bars: Base (`[B]`), Pigeon (`[S]`), Cloud Teacher (dashed reference line, no numeral to stay at 3 numbers). | "We tested on messages written by people in this building, locked before scoring. The base model left **[B]** boxes to fix per message. Pigeon left **[S]**, close to the large cloud model we learned from, completely offline." |
| **3:45–4:15** | Click to delivery slide with 10 s silent loop of connected Hub receiving SMS → ClickHouse → Gemini brief. | **S3:** `Carried or texted to rescuers.` Four clean icons: Phone → Aid point / SMS → Hub → Coordinator. | "To reach a rescuer, a neighbour carries the code to a Berlin aid point or radio bus, or sends it as one short SMS on one bar via Vonage. Outside the dark area, ClickHouse stores each report once, responder verification protects addresses, Gemini drafts a short shift brief without changing any report, and Aikido scanned the code." |
| **4:15–4:30** | Click to final Band slide. Play the clean 2-second chirp once into silence. | **S4:** The 23-square Band alone on `#0E1012` charcoal. | "That was her whole message." *(2 s chirp)* "Thank you." |

*(Distil Track 5-min variant: keep 0:00–3:45, replace 3:45–4:15 with 30 s on our controlled **R2 Aimed vs. R3 Random** experiment from `RUNLOG.md` + model size vs. cloud teacher.)*

---

## 2. The Slide List (4 Minimal Slides — Strictly ≤6 Words Each)

Design system: matte charcoal `#0E1012`, off-white grotesk + tabular mono, 4 box-state colours only (outline, teal, amber, crimson) + emerald seal, minimum 40 px text. Zero bullets. Zero exclamation marks.

| # | Exact Slide Text | Words | Purpose |
| :-: | :--- | :---: | :--- |
| **S1** | **Berlin. January. Power and signal gone.** | 6 | 1-line problem anchor (no stats dump). |
| *(Live)* | **Scan. You are the rescuer.** *(in-app QR view)* | 5 | Whole-room URL-fragment multilingual proof. |
| **S2** | **Boxes she must fix.** | 4 | Clean bar chart: Base (`[B]`), Pigeon (`[S]`), Cloud Teacher line. |
| **S3** | **Carried or texted to rescuers.** | 5 | 4-icon delivery line + 10 s silent connected Hub clip. |
| **S4** | *(The 23-square Band alone — zero words)* | 0 | Final chirp + clean close. |

*(Q&A-only backup slides — NEVER shown unless asked: Full 8-row scoreboard matrix, Suite D clinical traps, R2 vs. R3 causal runlog, Prior Art table, 1870 Dagron origin, Stranger Test + form decisions data, Distribution/SDK overview.)*

---

## 3. Two-Minute Solo Video Shot List (`1:55` Target, Film & Edit Sun 10:30–12:00 CET)

Kit: second phone propped on a stack of books shooting straight down at the desk (MacBook keyboard edge + Android phone side-by-side) + QuickTime screen rec + Android screen rec + `ffmpeg` on GX10 (`ffprobe ≤ 118 s`, burnt-in captions, real 2 s chirp, calm single-take voiceover, zero music needed).

| # | Time | Shot | Burnt-In Caption |
| :-: | :--- | :--- | :--- |
| **V1** | `0:00–0:08` | Charcoal slate (`S1`) → cut to Wi-Fi switched OFF in macOS menu bar & phone swiped into Airplane Mode. | `Berlin, January 2026. Laptop offline. Phone in airplane mode.` |
| **V2** | `0:08–0:46` | **One continuous unedited overhead take (PiP screen rec synced on click):** set judge-style floor + tap *Sugar low* (or *Pen empty*) → boxes tick live, Urgency lights last, Band fills → tap Confirm → Airplane-Mode phone scans QR (or decodes 2 s chirp) → German rescue card appears with matching emerald seal. | `Live input -> 23 bytes -> zero-AI phone in German.` |
| **V3** | `0:46–1:00` | Phone screen rec: tap `DE → UK → AR → TR → EN` (same Band, instant flip), then tap one Base32 character → red CRC refusal → tap back → green seal. | `Same 23 bytes, every language. One changed character is refused.` |
| **V4** | `1:00–1:22` | Screen rec: flip `Fine-tune: OFF` → Diff Theatre red rows held 3 s → crossfade to S2 chart + R2 Aimed vs. R3 Random caption. | `Same laptop and prompt before training. Room set: Base [B] vs Pigeon [S].` |
| **V5** | `1:22–1:46` | Real connected Hub capture: 42-char Vonage SMS arrives → ClickHouse deduplicates Audio + SMS into 1 record → Vonage Verify unlocks floor → Gemini cites packet IDs in shift brief → Aikido `0 critical / 0 high` release scan. | `Outside the blackout: Vonage, ClickHouse, Gemini, Aikido. Never edits a report.` |
| **V6** | `1:46–1:55` | The 23-square Band alone + repo URL + clean 2-second chirp into silence. | `Pigeon. 23 bytes. Offline.` |

---

## 4. Top 8 Jury Questions (1–2 Plain, Crisp Sentences Each)

1. **"Why not just use a tap-button form?"**
   Messages from people here carry multiple facts across 39 fields, and when we asked German-only volunteers to fill a German form from Ukrainian and Arabic notes, they scored nearly zero without a translator. Pigeon is the translator, and the confirmation card the sender checks *is* the form so she can fix any box with one tap.
2. **"How does it actually reach a rescuer if there is no signal?"**
   In zero-signal areas, a neighbour carries the QR or short audio tone to a staffed emergency point or radio-linked bus (Berlin ran Kat-Leuchttürme and BVG radio buses in January), where staff read German offline and relay by radio. On a weak single bar or mesh radio, the exact same 23 bytes fit in one 42-character GSM-7 SMS via Vonage or one LoRa packet.
3. **"What stops the model from hallucinating a wrong medical fact?"**
   Three layers: the sender always verifies the exact 23 bytes rendered back in her own language before sending, the model is trained with a clinical safety veto tested on a sealed 40-case trap suite (including low blood sugar never triggering insulin), and the rescuer's phone runs zero AI so it cannot invent text or change urgency.
4. **"How would you distribute this so people actually have it before a blackout?"**
   We do not expect citizens to download a blackout app in advance. The receiver is an open Apache-2.0 web page under 200 kilobytes for aid points and fire services, while the encoder ships as an SDK for apps people already carry — satellite messengers like Garmin inReach, Meshtastic, and public warning apps like NINA or nora.
5. **"Isn't this already done by Google's patent, RescueCodec, or EchoSign?"**
   Google filed a patent on satellite SOS compression, RescueCodec in Cologne built a rule-based 23-byte packet, and EchoSign ran Gemini on the receiver. We combine a distilled multilingual edge model — benchmarked directly against RescueCodec's Apache-2.0 rules — with a zero-AI deterministic receiver that renders in the rescuer's language.
6. **"Why this model size, and how do you know Distil training caused the gain?"**
   Our quantized 2B student (`Qwen3.5-2B`, or `Qwen3-1.7B` fallback) runs warm inside an 8-gigabyte MacBook Air alongside its base model for the live toggle. To prove causation, we kept prompt, schema, and row count fixed and ran an overnight controlled comparison of aimed hard-slice training data (R2) against equal random data (R3).
7. **"Why five partner tools — isn't the Hub using a cloud LLM again?"**
   The offline emergency path uses zero cloud APIs. Outside the blackout area, each partner has one boundary: Vonage receives 1-bar SMS and verifies responders with 2FA, ClickHouse deduplicates across channels, Gemini writes a shift brief citing stored packet IDs without ever editing a report, and Aikido scans the release.
8. **"Was the live demo scripted, and what happens if the model misses live?"**
   All 33 combinations of the judge's floor and condition deck were run on both models on this exact laptop before freeze and hashed into the release tag. If it misses on an unscripted sentence, the sender sees the mistake in her own language on the confirmation card and fixes it in one tap, or sets the one-bit follow-up flag.

---

## 5. First Build Steps — Ordered Checklist (Starting RIGHT NOW, Sat 22:20 CET)

**Directory Ownership (Zero Merge Conflicts, Zero Shared Lock Scripts):**
- **Agent A (`distil/`, `eval/`, `stage/` + GX10):** Distil pipeline, GX10 merge/quant/eval, `score.py`, 33-combo Air verification.
- **Agent B (`codec/`, `render/`, `sender/`, `receiver/`):** TS `PacketV1`, 5-lang renderer, Streaming Form + 23-Byte Band + Diff Theatre, Offline Receiver PWA (`#PGN1:` fragment + tamper).
- **Agent C (`hub/`, `deploy/`):** FastAPI + `chDB` 3-table DDL, Vonage SMS/Verify, Gemini grounded brief, Aikido App + CLI scan, Vercel static deploy of `receiver/`.
- **Founder:** Seed fixes, native Ukrainian check on the 3 cards, Venue Form QR, physical M2+Android handoff, rehearsals.

### Phase 1 — Distil First (`Sat 22:20–23:50 CET` — Critical Path!)
1. **[22:20 · Agent A — 10 min] Gate 0 GX10 Smoke + Seed Converter:** Test `Qwen3.5-2B` (`merge.py` → `b12774` GGUF `Q4_K_M` → JSON smoke on M2 Air with `enable_thinking: false`). Green = lock `Qwen3.5-2B + 0.8B`; any snag = instant switch to cached `Qwen3-1.7B + 0.6B`. Simultaneously convert `prep/seeds_draft.jsonl` to two-turn Distil JSONL (10-key order, `urgency` last, sorted sub-keys) and add `uk1`, `en1`, and all 3 stage cards to `eval/check_leakage.py`.
2. **[22:20 · Founder — 20 min, parallel] Fix Seed Contradictions & Post Venue QR:** Fix the named seed bugs (`de1, ar1, de3, en5, tr1, tr2, tr5, ar4, uk6, en2/uk2/ar2`) and rewrite `ar5` *(do NOT block R1 on the 10 new seeds — fold those into R2!)*. Post the 2-page Venue Form QR (`Page 1` free text only, `Page 2` ground-truth ticks) in Discord + hall.
3. **[22:45 · Agent A] Upload `DS1` + Teacher Round + Set A:** Upload root dataset with verified `config.yaml` (`parallel=32`, `epochs=2`, `batch=4x4`, `lr=2e-4`, safety-veto `<score>` judge) → run 2× Teacher eval → generate & audit 150-row Set A.
4. **[23:05 · Founder + Agent A] Freeze Prompt & Launch R1a + R1b by `23:45`:** Review 20 teacher rows, fix any rule once, freeze prompt/schema → smoke 128 train rows → generate 1,500 rows → GX10 `audit_data.py` purification → **launch R1a (`2B`/`1.7B`) + R1b (`0.8B`/`0.6B`) by `23:45`!**

### Phase 2 — Codec, Streaming Visuals, Room QR & Connected Hub (`Sat 22:20–Sun 02:00 CET`)
5. **[22:20 · Agent B] Canonical Codec & Renderer:** Build TS `PacketV1` (`BigInt`, CRC-16, Crockford `PGN1:`, `sender_lang` in bits `165..167`, verified Olena vector `14001861CA9AF8897928D300000202000203010C237585` + 200 golden vectors) + 5-lang zero-AI renderer (incl. English read-back diff mode & Ukrainian floor note).
6. **[22:20 · Agent C] Hub + Aikido + Static Receiver Deploy:** Connect **Aikido GitHub App** on first push → build `hub/` (`chDB` 3-table DDL + unpack-only `codec.py` passing 200 vectors + Vonage HS256 SMS webhook + allowlisted Verify v2 + live-pinned Gemini `CoordinatorBrief`) → deploy static `receiver/` to Vercel for the whole-room `#PGN1:` fragment QR!
7. **[23:15 · Founder] Native Ukrainian Check (10 min):** Verify Olena's 3 stage card texts (`Pen empty`, `Pen full`, `Sugar low`, using `немовля`) with a Ukrainian builder at the venue; freeze `stage/space.jsonl` (33 gold combos) inside quarantine.
8. **[23:30–01:45 · Agent B] Build v3.0 Sender & Receiver:** Sender stage view (floor stepper + 3 cards + `stream: true` live **Form** ticking + **23-Square Band** + **Diff Theatre** `Fine-tune: OFF` + QR + `ggwave`) and Receiver PWA (`#PGN1:` URL fragment + `navigator.language` + Band header + tap-to-tamper CRC refusal + CacheFirst SW).
9. **[00:30–01:50 · Agent A] Score R1 → Launch Causal R2 & R3:** Merge/quant/score R1 on GX10 (`score.py` with `fixes_needed`, `invented_facts`, `downgraded_criticals`) → author/seal **40-row Suite D** → add 10 new seeds + launch **R2 (600 aimed)** & **R3 (600 random control)** by `01:45` with bounded GX10 watcher (hard stop `07:00`).

### Phase 3 — Three Hard Cut Gates (`Sun 02:00 → 13:30 CET`)
- **Cut Gate 1 (`Sun 02:00`):** Airplane-Mode QR M2→Android works + whole-room `#PGN1:` fragment loads + R1 beat Base & R2/R3 queued + Hub ingests 1 real packet & Gemini brief runs. **Protected Sleep `02:00–06:30`.**
- **Morning Lock (`06:30–08:00`):** Select winning model strictly on **Set A + Air runtime gate** (keep Suite D & Set B sealed!) → `scp` GGUFs to Air → run **`eval/run_stage_space.py` on the Air** (all 33 combos, hash into README) → remediate Aikido findings (`0 Crit / 0 High`).
- **Cut Gate 2 (`Sun 08:00`):** All 5 Must Partners + 3/3 offline runs green → optional 1-button Gradium German WAV (`hard stop 09:00`), else cut cleanly. Run **Venue Wave 2** + **5-min Stranger Test** (`08:00–09:15`).
- **Final Freeze (`09:30–10:30`):** Blind Set B adjudication → freeze (`SET_B.sha256`) → **ONE** GX10 sweep across Set B + sealed Suite D → populate `scoreboard.json`, Slide S2, README (**zero brackets!**) → **Cut Gate 3 Hard Code Freeze `10:30` (`v1.0-demo` tagged with stage-space SHA-256)**.
- **Film & Rehearse (`10:30–13:30`):** Film & assemble `1:55` video (`10:30–12:00`) → hall audio/QR check + 3 stopwatch rehearsals obeying the 3-number budget → **Submit by `13:30 CET`**.
