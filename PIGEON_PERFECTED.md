# PIGEON PERFECTED (v2.0 — Tri-AI Audited Solo Master Plan)

> **Event:** BIG BERLIN HACK 2026 · The Delta Campus, Berlin (Sat 28 Nov – Sun 29 Nov 2026)  
> **Clock:** Sat 28 Nov **21:45 CET** → Hard Code Freeze **Sun 10:30 CET** → Target Submit **Sun 13:30 CET** (Hard **14:00**) → Finals **15:30 CET**  
> **Track:** Distil Labs *"Going Offline"* (€2,500) → **€10,000 Grand Final** + Side Prizes (**Aikido €1,000**, **Vonage 2FA**, **ClickHouse**, **Google Gemini**, conditional **Gradium TTS**)  
> **Builder & Hardware:** Solo founder + 3 parallel AI coding agents · **MacBook Air M2 (8 GB, offline stage kiosk)** + **Android zero-AI PWA** + **ASUS Ascent GX10** *(128 GB unified build/merge/quant/eval factory — never used on stage!)*  
> **Audited & Synthesized In Parallel On High Reasoning By:** **Gemini 4 Neon** + **Claude Opus** + **Codex GPT-6.2-Astra**  
> **Companion Frozen Docs:** [`SPEC.md`](./SPEC.md) *(Wire, Schema, GX10/M2, 5 Partners)* · [`EVAL.md`](./EVAL.md) *(Distil Plan, 16 Seed Fixes, Beats-Teacher Safety, Tap-Form Study)*

---

## 0. One-Screen Executive Summary

- **What Pigeon Is:** Named after **René Dagron's November 1870 Siege of Paris microfilm pigeon post** (*heavy craft on the sender, tiny carrier in the middle, dumb lantern projection on the receiver*), **Pigeon** is a distilled on-device AI model running **100% offline** on an 8 GB MacBook Air that shrinks a panicked, free-text help message in **5 languages (DE, EN, UK, TR, AR)** into a language-free **23-byte binary packet (`PacketV1`)**.
- **Asymmetric AI Architecture (The Moat):**
  - **Sender (Offline Dark Zone — 0 network requests):** Distilled SLM extracts 10 fields / 32 four-state slots (`unknown ≠ no`) as constrained JSON → renders back in the **sender's own language** as a 1-tap Confirmation Card → plain code packs **23 bytes** (+ device GPS, UTC minute, `sender_lang`, CRC-16).
  - **Receiver (Offline Field Phone — ZERO AI, ≤200 KB PWA):** Decodes the 23 bytes via sound (`ggwave`) or QR (`PGN1:...`, 42 GSM-7 chars) and renders deterministic German/English rescue facts via static templates — **physically incapable of hallucinating or shifting urgency** *(citing Ticona & Anastasopoulos, arXiv 2602.13452, Feb 2026)*.
  - **Connected Leitstelle Hub (Across the Blackout Line):** Outside the outage perimeter, identical 23-byte packets arriving via **Vonage 1-bar SMS** (42 GSM-7 chars = 1 segment vs 3 UCS-2!) or Kat-Leuchtturm / BVG bus sync land in **ClickHouse (`chDB`)** (deduplicated across channels), gate PII behind **Vonage Verify v2**, feed **Google Gemini** live multi-incident handoff briefs & `<70`-char `didnt_fit` follow-ups (strictly grounded on ClickHouse IDs — zero dispatch authority!), and pass **Aikido Security** SAST/SCA/secret gates.
- **Signature Stage Moment:** Wi-Fi OFF (`0 external requests`). A judge picks a floor (`2–12`) → typed into Olena's Ukrainian message → local distilled model packs **23 bytes** → crosses the table as a 2-second chirp (with zero-friction QR courier fallback built into the story) → **judge holds an Airplane-Mode, zero-AI phone and reads their own floor aloud in German**. Then switch off the Distil fine-tune (same prompt, same schema) to show the live Base vs Tuned difference + honest held-out scoreboard!
- **Tagline:** *"We distilled the model so it could distill the message."* · **Close:** *"Berlin had five days. Kyiv has a schedule."* [2-second chirp] *"That was her whole message."*

---

## 1. Fifteen Real Bugs Caught & Fixed Before Writing Line 1 (Tri-AI Audit)

Running Gemini 4 Neon, Claude Opus, and Codex GPT-6.2 in parallel exposed **15 high-impact bugs** in `PLAN.md`, `PIGEON_PLAN_v1.md`, `prep/seeds_draft.jsonl`, and `s_*.md` that would have sabotaged scores or stage credibility:

| # | Severity | Bug Found in Drafts | Exact Tri-AI Fix Locked in v2.0 |
| :-: | :--- | :--- | :--- |
| **1** | **CRITICAL** | **Stage Demo Leakage:** `prep/seeds_draft.jsonl` literally contains Olena's verbatim message (`uk1`), its English translation (`en1`), and Arabic template clone (`ar5`)! | **Quarantine `uk1` & `en1` immediately; rewrite `ar5`** with an independent scenario (father, Humalog vial, no pharmacy). Enforce automated `eval/check_leakage.py` firewall! |
| **2** | **CRITICAL** | **False Gzip Claim:** Drafts claimed Olena's Ukrainian text (~312 B) gets *bigger* under `gzip`. **Measured truth:** Olena UK is **`329 B` UTF-8 → `205 B` gzip-9 → `162 B` brotli-11** (only texts `<~80 B` grow under gzip). | Compute live bytes! Even better stage truth: **Brotli-11 squeezes English (`123–125 B`) under `140 B`, while German (`159 B`), Turkish (`142 B`), Arabic (`154 B`), and Ukrainian (`162 B`) are ALL `REFUSED`!** |
| **3** | **CRITICAL** | **Distil `config.yaml` 8× Slow & Invalid Keys:** Missing `llm_num_parallel_requests: 32` & fast `tuning:` (`batch 4×4, lr 2e-4, epochs 2`); invalid keys (`base.enable_thinking`, `mutators[].description`, `-d` instead of `--destination`, missing `<score>` tag). | Use exact verified Distil `0.43.0` CLI flags & schema from `tools/distil-hackathon/hackathon.md` (full copy-paste YAML in `EVAL.md`). |
| **4** | **CRITICAL** | **16 Seed & Schema Inconsistencies:** Flat JSONL format, `urgency` first instead of last, **unsorted sub-keys fighting `json_schema` grammar**, `dialysis`/`infant` urgency contradictions, `de1` cold room=`hypothermia`, `de3` e-wheelchair=`powered_device`, `ar1` ventilator=`breathing`, `tr5` neighbour mixed into household, `малюк` (toddler) vs `немовля` (infant <12m). | Lock exact 10-key order (`urgency` LAST), alphabetical sub-keys, crisp urgency rubric, clinical coupling table, and rewrite/expand to 37–40 clean gold seeds (`EVAL.md` §2). |
| **5** | **CRITICAL** | **Iter 3 Broke Distil's Freeze Rule:** Draft Iter 3 (`evidence-first JSON`) mutated the output schema/prompt, voiding comparability under Distil's guide. | Replace with a **true controlled causal experiment**: **R2 (DS1 + 600 aimed hard-slice rows)** vs **R3 (DS1 + 600 random same-mix rows)** under the EXACT same frozen prompt & schema! |
| **6** | **CRITICAL** | **Ukrainian Floor-Numbering Safety Bug:** In Ukraine, `"1 поверх"` = German **EG (0)**, so `"4 поверх"` = German **`3. OG`** — rescuers would go 1 floor too high! Also Hub lost `sender_lang` over audio/QR. | Pack **`sender_lang`** (`0..6`) into the **3 unused padding bits (`165..167`)** at **ZERO byte cost**! Receiver adds `(ukr. Zählung: EG = 1)` for `uk` senders AND Hub knows which language to draft `didnt_fit` follow-ups in! |
| **7** | **CRITICAL** | **GPS & Time Bit Collisions:** Scaling GPS by `16777215` collided with `0xFFFFFF`/`0x000000` unknown sentinels; `time=0` collided with `2026-01-01T00:00Z`. | Lock GPS scale **`16777214` (`0xFFFFFE`)** with **`0xFFFFFF, 0xFFFFFF` = `GPS_UNKNOWN`**; lock `time = 1 + floor((unix_s - 1767225600)/60)` with `0 = unknown`. |
| **8** | **CRITICAL** | **Two ClickHouse Bugs:** `SummingMergeTree` MV on `ReplacingMergeTree` **double-counted** Audio+SMS duplicates; AND late duplicates **reset `status='dispatched'` back to `'open'`**! | Split into **immutable `packets` + `packet_status` (`ReplacingMergeTree(updated_at)`) + `arrivals` (`MergeTree`)**, computing metrics via **`uniqExact(packet_hash)`**! |
| **9** | **HIGH** | **Triage Score Overflow:** `urgency × 10,000` allowed urgency-2 (`max 11,950`) to overtake urgency-3! And `infant="no"` got scored! | Lock **`score = 16384*urgency + ...`** (secondary max `14,350 < 16,384`) and count `infant` ONLY for `yes | critical`. |
| **10** | **HIGH** | **3 Conflicting Wire Envelopes & Olena Vector Drift:** `PGN1:` Base32 vs `PG1:` Base64URL vs `32 ASCII chars`, plus `s_build.md` Byte 14 `0x82` leaked `elderly_frail`. | Lock **`PGN1:<37-char Crockford Base32>` (42 GSM-7 chars, uppercase QR Alphanumeric Mode)** + verified canonical vector `14001861CA9AF8897928D300000202000203010C237585` (`SPEC.md` §1). |
| **11** | **HIGH** | **Venue Form Keyword Leakage:** Showing checkboxes *before* writing fed volunteers exact schema keywords. | Switch to **2-page form: Page 1 writes freely (zero checkboxes); Page 2 labels ground truth** (`EVAL.md` §5). |
| **12** | **HIGH** | **Stale Gemini Slug (`gemini-2.5-flash`):** Retiring Dec 1, 2026! | Discover & pin live model at startup via `client.models.list()` (target `gemini-3.8-flash` / advertised `*flash*` model). |
| **13** | **HIGH** | **Unmeasured Base Failure Scripted on Stage:** Never promise "Base drops insulin (`#1 → #14`)" before measuring Base on Olena! | Measure Base on final Olena text first; if Base drops insulin → live toggle; if Base passes Olena → show the exact frozen held-out trap where Base drops insulin + aggregate count! |
| **14** | **HIGH** | **GX10 Ignored in Model Choice & `llama.cpp` Build Pin:** `v1` rejected `Qwen3.5-2B` solely for 8 GB Mac merge RAM; brew `llama-server` on Air is pinned to `b12774`. | Run a **10-min Gate 0 smoke on GX10** (`Qwen3.5-2B` + `0.8B` via `merge.py` + `b12774` GGUF) — if green in 10 min, run `Qwen3.5-2B + 0.8B` (248k vocab, VEKTOR parity!); if ANY snag, instantly fall back to already-cached `Qwen3-1.7B + 0.6B` (`--lora`)! |
| **15** | **HIGH** | **Over-Scoped 16-Hour Solo Plan:** Two PWAs, full-duplex Gradium AudioWorklet, ClickHouse Cloud, Tavily, ultrasonic, SVG map, 10k dual-language Hypothesis tests = guaranteed burnout. | Right-size to **5 Must Partners + Conditional Gradium TTS button** + single TS codec (unpack-only Python port) + 3 hard binary cut gates (`§6`). |

---

## 2. Answering the Two Killer Judge Questions WITH HARD DATA

### Q1: "Why Not Just a Tap-Button Form?" — Three Concrete Proofs + Live Micro-Study

We do **not** hand-wave this — we prove it with **3 layers of hard data** (and build the UI **once** by making the Confirmation Card editor double as the Baseline Tap Form!):

1. **Live Venue A/B Crossover Pilot (`eval/tap_form_study.py`, Sun 08:15–09:15, `n = 8–12` volunteers):**
   - **Condition A (Good Localized Tap Form):** Empty Confirmation Card with direct 4-state buttons in the volunteer's language (fair, fast baseline — not a strawman!).
   - **Condition B (Pigeon):** Volunteer types freely in their own language → Pigeon pre-fills the exact same card → volunteer reviews/edits and taps Confirm.
   - **Counterbalanced Latin square** (2 matched scenario cards per person, each with an indirect shortage, a real negation, a counting puzzle, and a floor detail; 90 s timeout; end-to-end clock includes typing + model latency + reading + taps).
   - **Logged Metrics:** `confirmed_within_90s`, `median_time_s`, `median_taps_and_commits`, `complete_reports`, `critical_omissions`, `invented_criticals`, `negation_errors`. *(If calm volunteers tap faster, report it honestly — our hypothesis is fewer manual field decisions and higher accuracy on rich/indirect reports, while keeping the manual form available from Screen 1 as a rescue path!)*
2. **The 3-Person "Stranger Test" (5 Minutes, Devastating Proof):**
   - Hand 3 German-only volunteers 5 Venue Set B messages written in Ukrainian/Arabic and ask them to fill the empty German form. Without translation, completion is **~0%**.
   - **Stage Line:** *"A tap form still needs a translator when a Ukrainian or Arabic resident arrives at a Berlin Kat-Leuchtturm. Pigeon IS the translator."*
3. **Exact Schema & Existing-Text Reality:**
   - Seed messages carry a **median of 3 non-unknown facts** inside `4^32` representable 4-state slot combinations (Olena requires **10 distinct semantic commits** across medical/hazards/needs/scalars before confirmation). And for already-written text (SMS, forwarded messages, paper notes handed to a volunteer), there is no form to tap.
   - **Punchline:** *"We didn't delete the form — we inverted it. Pigeon turns the form from a 10-decision barrier in the dark into a 1-tap confirmation and undo button."*

### Q2: "How Does It Actually Reach a Rescuer?" — Airtight Berlin-Verified Physical Delivery

Never claim sound across a room is the emergency network, and never claim carriers/satellites that don't exist in Germany today. Present the **4 Honest Physical Hops** + **3 Explicit Delivery Statuses (`Confirmed on sender` → `Received at relay` → `Acknowledged by operator`)**:

| Hop / Regime | Real Physical Mechanism (Verified) | Why 23 Bytes (`42 GSM-7 chars`) Changes Everything |
| :--- | :--- | :--- |
| **1. Zero Bars — Aid-Point Courier *(Berlin Jan 2026 Reality)*** | Resident or neighbour walks/carries QR (`PGN1:...`) or plays 2 s audio chirp to a staffed **Berlin Kat-Leuchtturm** or **BVG radio-linked bus** (Berlin's official Jan 2026 emergency relay points!). Staff decode German instantly on a zero-AI phone and relay via existing BOS/vehicle radio. | A German volunteer reads a Ukrainian/Arabic citizen's exact crisis in <1 s with zero AI hallucination. *(We cite Berlin's Jan 2026 BVG radio buses as evidence for the staffed relay point, NOT a historic QR deployment!)* |
| **2. Flickering 1-Bar Edge — GSM-7 SMS *(Live Vonage Demo)*** | While tower batteries hold and 4G/5G IP data collapses under congestion, SMS traverses signaling channels. Resident/courier taps native `sms:` link sending **`PGN1:<37-char Base32>` = 42 GSM-7 chars (1 atomic segment)** to the provisioned Vonage number → Leitstelle ClickHouse Hub. | Olena's raw Ukrainian text is **3 concatenated UCS-2 segments** (`67 chars/seg`); Pigeon collapses it to **1 GSM-7 segment (26% of cap)** in any of 5 languages! |
| **3. Off-Grid Community Mesh — Meshtastic `EU_868`** | Two battery-powered LoRa nodes on `EU_868` (~237 B MTU, 10% duty cycle; UZH Zürich urban field test arXiv 2509.22568 measured **1.2 km at 92% PDR**). Send `PGN1:...` over stock text channel to a staffed gateway. | Raw Ukrainian (`329 B`) exceeds a single LoRa packet; `23 B` / `42 c` uses ~1/10th the airtime under duty-cycle congestion. |
| **4. Daily Satellite & SDK Distribution *(Zero New App Download)*** | Open Apache-2.0 decoder (`~170 KB` PWA + spec) for Kat-Leuchttürme/THW. Licensed encoder SDK targets **daily bandwidth-constrained apps** (**Garmin inReach** 160-char texts, **Meshtastic**) and public warning/SOS apps (**NINA**, **KATWARN**, **nora** with operator agreement). *(Honest DE note: Apple Emergency SOS works in DE via Apple's flow; Telekom's Starlink D2D targets early 2028.)* | Solves the "nobody installs a blackout app ahead of time" objection AND gives Pigeon daily commercial buyers who pay per byte! |

---

## 3. Right-Sized Solo Partner Stack (5 MUST + 1 Conditional P1 + Hard Cuts)

*(Exceeds the 4-partner minimum with buffer, zero "sponsor soup", and 100% landable solo in 16 hours!)*

| # | Partner | Zone | Tier | One Essential Job (Zero Bloat) |
| :-: | :--- | :--- | :--- | :--- |
| **1** | **Distil Labs** | Dark Zone (Offline Sender) | **MUST (Track Core)** | Distilled `Qwen3.5-2B` + `0.8B` (or Gate-0 fallback `Qwen3-1.7B` + `0.6B`), causal R2 vs R3 iterations, offline `llama-server` on 8 GB Air. |
| **2** | **ClickHouse (`chDB`)** | Lit Zone Hub + Eval | **MUST** | Embedded `chDB` (`Session("state/chdb")`): 3-table dedup-safe schema (`packets`, `packet_status`, `arrivals` + `uniqExact(packet_hash)`) + eval warehouse. *(Cut Cloud mirror!)* |
| **3** | **Vonage** | Blackout Bridge + Lit Zone | **MUST** | Real 42-char 1-bar inbound SMS (`Messages API` w/ HS256 JWT + raw-body `payload_hash`) + `Verify v2` 2FA on pre-allowlisted responder account unlocking floor/GPS + outbound ACK SMS. |
| **4** | **Google Gemini** | Lit Zone Hub (**Live Core Path**) | **MUST** | Live pinned `*flash*` model (`client.models.list()`, e.g. `gemini-3.8-flash`) taking bounded, redacted ClickHouse snapshots → grounded `CoordinatorBrief` (groups logistical blockers, cites ONLY verified `packet_hash` IDs, drafts `<70`-char `didnt_fit` follow-ups in `sender_lang` — zero dispatch authority, zero single-packet edits!) + Frontier Eval row. |
| **5** | **Aikido Security** | Dev / CI / Security | **MUST (€1k Prize)** | Connect GitHub App tonight (Sat 22:30) + run `aikido-local-scanner` on release commit → authentic findings → real commit fixes → clean 0 Crit/High report + `SECURITY.md`. |
| **6** | **Gradium** | Lit Zone Hub | **Conditional P1 (Gate 08:00)** | **ONE button: *"Briefing vorlesen"*** (`await client.tts(...)` → German WAV readout of validated brief). **Hard-cut** AudioWorklet/ASR voice agent & Phonon! |
| — | **Tavily** | — | **HARD CUT** | Zero ROI vs solo clock; static Berlin shelter list suffices. |

---

## 4. Unforgettable 5-Minute Grand Final Pitch & 2-Minute Code-Film

### 4.1 Five-Minute Stage 2 Grand Final Script (`4:50` Spoken — Zero Bracket Placeholders!)

| Time | Beat | Action / Visual | Exact Key Lines |
| :--- | :--- | :--- | :--- |
| **0:00–0:32** | **1870 Paris → Berlin Jan 2026** | Matte charcoal `#0E1012` → 1870 Dagron microfilm SVG → hard cut `BERLIN · 3–7 JAN 2026 · 45,400 HOMES` + `Fictional household` label. | *"November 1870. Paris is under siege. Every telegraph line is cut — except carrier pigeons carrying one gram. René Dagron invented microfilm: heavy craft on the sender, a tiny carrier in the middle, and a dumb lantern projecting letters onto a wall inside Paris. This January, 45,400 Berlin homes lost power and mobile reception for five freezing days. Olena writes for help in Ukrainian — the language she panics in. Her mother's insulin pen is empty, the lift is out, there are four people upstairs, and her infant is freezing."* |
| **0:32–0:58** | **`REFUSED` 140 B & Brotli Language Tax** | Live Sender UI: Olena UK (`329 B` UTF-8 · `205 B` gzip · `162 B` brotli) hits red `140 B` profile ceiling → **`REFUSED`**. Flip to 5-lang bars flattening to `23 B`. | *"This audio profile stops at 140 bytes. Her message is 329 bytes. Even gzip leaves 205 bytes and max-level brotli leaves 162 — **refused**. Look at the language tax: brotli squeezes English under 140 bytes, while German, Turkish, Arabic, and Ukrainian are all refused — and Cyrillic cuts SMS to 67 characters per segment. Only understanding shrinks it. Twenty-three bytes. **Ukrainian costs the same as English.**"* |
| **0:58–2:00** | **Signature Live Moment (Judge Becomes Rescuer)** | Wi-Fi OFF visible + blank Airplane-Mode phone. *"Pick a floor from two to twelve."* Insert into UK text → Distill → Ukrainian Confirmation Card → 2 s chirp *(4 s pivot: "Too loud in here — let's hand it over as QR")* → hand phone to judge. | *"Radios off. This 8-gigabyte MacBook is a Kat-Leuchtturm kiosk. Pick a floor, two to twelve... [Seven]. Look: Pigeon renders those exact 23 bytes back into Ukrainian so she verifies every fact before sending. Now — 23 bytes across the table."* [Chirp / QR → hand phone] *"Airplane mode, no SIM, zero AI — a 170-kilobyte web page. Could you read the floor and the insulin line aloud?"* [Judge reads German + **gemeldete Etage: 7 (ukr. Zählung: EG = 1)**!] *"Like Dagron's lantern, zero AI on the rescuer's phone. It cannot hallucinate or shift urgency."* |
| **2:00–2:50** | **Distil Proof (Base vs Tuned + Scoreboard)** | Switch to Base weights (same prompt & schema): show exact live diff *(if Base drops insulin on Olena, show `#1 → #N`; if Base passed Olena, show frozen held-out trap where Base dropped insulin!)*. Flash **Scoreboard** (Rules, RescueCodec, Base, Tuned, Teacher, Clinical Safety Suite D, Frontier, size & M2 p95). | *"Same prompt, same JSON schema, Distil fine-tune off."* [Show exact measured miss.] ***"We distilled the model so it could distill the message."*** Read exact held-out counts aloud: *"On [N] messages written by people in this room, base got [B]/[N] complete, RescueCodec's rules got [R]/[N], Pigeon got [S]/[N] — and on our 40-case clinical safety suite, Pigeon scored [X]/40 next to our GLM-5.3 teacher's [Y]/40, completely offline in [SIZE] MB."* |
| **2:50–3:15** | **"Why Not a Tap Form?" Data Card** | Show measured A/B pilot table (`n=8–12`) + Stranger Test (`0%` DE volunteer on UK/AR note). | *"Why not a tap form? We built a fast localized form and timed [N] volunteers here head-to-head: [exact measured times/taps/accuracy]. And when we gave German-only volunteers Ukrainian and Arabic notes, a form got 0% without a translator. Pigeon IS the translator — and turns the form into a 1-tap confirmation card."* |
| **3:15–3:55** | **Crossing the Blackout Line (Connected Hub)** | Show **clearly labeled recorded connected run** (or 2nd connected screen): real 42-char `PGN1:` SMS → **Vonage** → deduplicated once in **ClickHouse `chDB`** → **Vonage Verify** unlocks floor → **Gemini** updates grounded multi-incident brief *(+ optional 5 s Gradium DE readout)* + **Aikido** 0-Crit badge. | *"How does 23 bytes reach a rescuer? A neighbour carries the QR to a Kat-Leuchtturm or BVG radio bus — just like Berlin's real January relay points — or sends one 42-character GSM-7 SMS on a single bar via Vonage. Outside the blackout perimeter, ClickHouse deduplicates across channels, Vonage Verify protects household locations, Gemini synthesizes multi-building handoff briefs without ever altering a packet fact, and Aikido verified zero critical findings."* |
| **3:55–4:35** | **Prior Art, Distribution & Pilot Ask** | 4-row Prior Art table (Google US 2026/0259905, RescueCodec, EchoSign, Pigeon) + Open Decoder / SDK bar (Garmin, Meshtastic, NINA/nora, Kat-Leuchtturm). | *"Google patented satellite SOS compression this April; RescueCodec in Cologne built a rule-based 23-byte packet last week; EchoSign used Gemini on the receiver. We combine a distilled multilingual edge model — benchmarked head-to-head against RescueCodec — with a zero-AI multilingual receiver. Open Apache-2.0 decoder, licensed encoder SDK for mesh, satellite, and warning apps. Our ask: one Kat-Leuchtturm drill in Berlin measuring delivery rate and time to human acknowledgement."* |
| **4:35–4:50** | **Unforgettable Close** | Charcoal screen + Olena's 23-byte amber hex (`14 00 ... 75 85`) + `23 B · confirmed rescue report`. | *"Olena's mother didn't have to walk down [seven] flights of stairs to reach a radio bus. Her message did. **Berlin had five days. Kyiv has a schedule.**"* [1s pause → clean 2s chirp → silence] *"That was her whole message. Thank you."* |

*(For the 5-min Distil Track Pitch: keep 0:00–2:50, swap the Hub beat for a **30 s live unscripted Distil judge trap** + **60 s `RUNLOG.md` causal R2-Aimed vs R3-Random walkthrough**!)*

### 4.2 Two-Minute Submission Video (`1:55` Target — `ffprobe`-Verified, Burnt-In Captions)
- `0:00–0:10` Cold open: 1870 Dagron → Berlin 3–7 Jan 2026 (`45,400 homes`, `Fictional household`)
- `0:10–0:25` Live byte meters (`329 B` UTF-8 · `205 B` gzip · `162 B` brotli → `140 B REFUSED`) + 5-lang Brotli tax collapsing to `23 B`
- `0:25–0:59` **One continuous unedited shot:** M2 Air + Android phone (radios off), live floor typed, Ukrainian confirmation card, real 2 s chirp (or QR), German readout with matching CRC badge
- `0:59–1:22` Base vs Tuned side-by-side + readable matched Scoreboard (incl. Clinical Safety Suite D + R2 Aimed ✓ vs R3 Random ✗ caption + Tap-Form data line)
- `1:22–1:44` Real 42-char Vonage SMS → `chDB` dedup → Verify unlock → Gemini cited brief (+ optional Gradium WAV) + Aikido 0-Crit release scan annotation
- `1:44–1:55` Kat-Leuchtturm drill ask, repo URL, `Berlin had five days. Kyiv has a schedule.` + 2 s chirp + end card

---

## 5. Solo 16-Hour Battle Plan (`Sat 21:45 → Sun 13:30 CET`) & Three Hard Cut Gates

**Clean Agent Partition (Zero Merge Conflicts):**
- **Founder:** Labeling policy, seed curation, participant recruitment (Venue Set B + Tap-Form pilot), physical M2+Android handoff, rehearsals & pitch.
- **Agent A (Claude Code):** `distil/` configs/seeds, GX10 merge/quant/eval pipeline (`eval/score.py`, `eval/audit_data.py`, `eval/check_leakage.py`, Rules/RescueCodec/Cloud rows, `RUNLOG.md`).
- **Agent B (Codex):** `codec/` (TS canonical + Python unpack-only port + 200 golden vectors), `render/` (5 langs + RTL), `sender/` + `receiver/` offline PWAs (w/ built-in Tap-Form A/B timer!).
- **Agent C (Gemini):** `hub/` FastAPI + `chDB` 3-table schema + Vonage Messages/Verify v2 + Gemini grounded `CoordinatorBrief` + Aikido scan & remediation (+ conditional Gradium TTS).

| Window (CET) | Founder | Parallel Agents (A · B · C) |
| :--- | :--- | :--- |
| **Sat 21:45–22:30** | Quarantine `en1`/`uk1`, fix 16 seed bugs, publish 2-page Venue Form QR in Discord/hall, verify Vonage SMS number & live `GEMINI_MODEL`. | **A:** 10-min **Gate 0 GX10 smoke** (`Qwen3.5-2B` vs fallback `Qwen3-1.7B` on `b12774`); upload `DS1`. **B:** Freeze TS `PacketV1` + golden Olena vector + 5-lang renderer. **C:** Scaffold `hub/` + `chDB` 3-table DDL + HTTPS tunnel + **connect Aikido App**! |
| **Sat 22:30–23:50** | Audit 150-row Set A + 40-row Safety Suite D; run 2× Teacher eval; freeze prompt; recruit Venue Wave 1. | **A:** Smoke 128 train rows → generate 1,500 → **launch R1a (`2B`) + R1b (`0.8B`) by 23:50**; run Base rows on GX10. **B:** Offline `sender/` (Confirmation Card + Byte Meters + QR) + `receiver/` PWA (QR + German render). **C:** Vonage inbound SMS webhook + Verify v2 + Gemini `CoordinatorBrief`. |
| **Sun 00:00–02:00** | Test first Airplane-Mode M2→Android QR/audio transfer; inspect R1 Set A errors; approve **R2 (600 aimed)** + **R3 (600 random control)** launches by `01:45`; test hall audio if accessible. | **A:** GX10 merge/quant/eval R1 (<2 min); GX10-purify R2 train set; launch R2 & R3 + bounded overnight GX10 watcher (hard stop 07:00). **B:** Wire `ggwave` TX/RX (binary test `00/80/FF`!) + built-in Tap-Form A/B mode. **C:** End-to-end real Vonage SMS → `chDB` → Verify → Gemini + Aikido baseline scan. |

> ### 🚦 CUT GATE 1 — SUN 02:00 CET
> **MUST PASS:** (1) Offline QR transfer M2→Android works in Airplane Mode; (2) R1 beat Base on Set A AND R2+R3 are queued; (3) Hub ingests 1 real packet into `chDB` + Gemini brief runs. **Hard cuts locked (no debate):** ultrasonic, spectrogram, SVG map, IndexedDB (use in-memory array), ClickHouse Cloud mirror, `geoDistance`, Gradium ASR voice agent, Tavily, ACK chirp, evidence-first schema, `examples/` PR.

| Window (CET) | Work |
| :--- | :--- |
| **Sun 02:00–06:30** | **PROTECTED SLEEP (4.5 HOURS).** Distil R2/R3 finish in cloud; bounded GX10 watcher merges, quantizes, and scores on Set A + Suite D while you sleep. |
| **Sun 06:30–08:00** | Pick winning artifact on Set A + Suite D; `scp` final GGUFs to M2 Air; verify 3 fresh offline runs w/ unannounced floors + M2 warm p95 `≤ 5 s`; fix Aikido findings; confirm real Vonage SMS leg. |

> ### 🚦 CUT GATE 2 — SUN 08:00 CET (GRADIUM GO / NO-GO)
> **MUST PASS:** Tuned GGUF live offline on Air + 3/3 Airplane-Mode transfers + all 5 Must Partners green. **ONLY IF 100% GREEN:** Agent C adds the single *"Briefing vorlesen"* Gradium German WAV button (hard stop 09:00). Otherwise **cut Gradium** cleanly (5 Must Partners already exceed the 4-partner minimum!).

| Window (CET) | Work |
| :--- | :--- |
| **Sun 08:00–09:30** | Breakfast **Venue Wave 2** (target 25–40 usable messages) + **Tap-Form A/B Pilot** (`n=8–12`) + **3-person Stranger Test** + native Ukrainian check on Olena (`немовля`). |
| **Sun 09:30–10:30** | Blind Set B adjudication (`ADJUDICATION.md`) → freeze (`SET_B.sha256`) → **ONE** GX10 full sweep (all rows, 10k bootstrap CIs, McNemar) → auto-populate `README.md` + `scoreboard.png` (**ZERO `[brackets]`**). Final Aikido scan on release commit (`0 Crit / 0 High`). |

> ### 🚦 CUT GATE 3 — SUN 10:30 CET (HARD CODE FREEZE)
> Tag `v1.0-demo`, record 1 unedited backup take, ZERO code changes after 10:30!

| Window (CET) | Work |
| :--- | :--- |
| **Sun 10:30–12:00** | Capture continuous M2+Android shot & connected SMS cutaway → render `1:55` Code Film on GX10 (`ffprobe`-verified, burnt-in captions, audible 2 s chirp). |
| **Sun 12:00–13:30** | Acoustic hall check (10/10 at 15 cm → audio default, else QR default) · 3 timed stopwatch rehearsals · clean-clone verify · **SUBMIT BY 13:30 CET** (30-min cushion before 14:00)! |
