# PIGEON — Distil Labs Pipeline Run Log (`distil/RUNLOG.md`)

> **Account Balance (Start):** `$200.00` (`20,000` cents)  
> **CLI Version:** `distil 0.43.0`  
> **Teacher & Judge:** `zai.glm-5.3-low-thinking` (`llm_num_parallel_requests: 32`)  
> **Primary Students:** `Qwen3.5-2B` (R1a) + `Qwen3.5-0.8B` (R1b) · *(Fallbacks ready: `Qwen3-1.7B` / `Qwen3-0.6B`)*

---

## Run History

| Timestamp (UTC) | Step | Dataset / Job ID | Parent ID | Config | Dry-Run Cost | Status / Notes |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| `2026-11-28T22:06:21Z` | **DS1 Root Upload** | `849843bc-e1ee-41d1-8cb9-584bd2c02bb9` | — | `distil/ds1/config.yaml` | `$0.00` | `JOB_SUCCESS` — 28 clean gold seeds (`en1`/`uk1` quarantined & deleted, `ar5` rewritten, all 11 EVAL.md §2.2 fixes applied; `check_leakage=0/28`, `audit_data=28/28`). |
| `2026-11-28T22:06:48Z` | **Set A Testgen (150 rows)** | `d38f01b9-f42a-45ea-83f7-f637a6cea35d` | `849843bc-e1ee-41d1-8cb9-584bd2c02bb9` | `distil/configs/config-testgen-150.yaml` | `$0.28` (`13,843` tok) | **`JOB_SUCCESS`** — Generated 173 rows; deterministic `audit_data.py` kept **171/173 (98.8%)**, rejecting 2 bugs (line 138 `urgency=0` violation; line 146 invalid key `'bedbound'` in `medical`). `check_leakage.py`: **0/171** violations against stage space & Suite D! |
| `2026-11-28T22:12:15Z` | **Suite D Sealed (40 traps)** | `eval/suite_d_sealed.jsonl` | — | `eval/build_suite_d.py` | `$0.00` | **SEALED** (`40/40` valid, 8 traps × 5 langs, 0 overlap with DS1/stage, registered in `check_leakage.py`). SHA-256: `eac1295b887c8b42bfd6ad0d905e92866ae9a862fb362af33f21cc3c64461dd5`. **DO NOT TOUCH UNTIL SUN 09:30.** |
| `2026-11-28T22:17:25Z` | **DS1 + Clean Set A Root** | `2001f221-33be-4e13-9606-d73d37938c04` | — | `distil/ds1_set_a/config.yaml` | `$0.00` | **`JOB_SUCCESS`** — 28 clean gold seeds (`train.jsonl`) + 171 deterministically audited & canonicalized Set A rows (`test.jsonl`). |
| `2026-11-28T22:17:30Z` | **Teacher Eval Round 1a** | `5f1085e7-0a31-48fc-8f8d-16f28fd29a9b` | `2001f221-33be-4e13-9606-d73d37938c04` | `zai.glm-5.3-low-thinking` | `$3.98` | **`JOB_SUCCESS`** — Distil `llm-as-a-judge=0.5696`, `ref_free=0.8363`; Determ: `valid=162/171`, `fixes=3.421`, `complete=52/171 (30.4%)`, `safety=101/171 (59.1%)`, `crit_recall=103/122 (84.4%)`. |
| `2026-11-28T22:17:35Z` | **Teacher Eval Round 1b** | `fbcdb86d-6add-48d6-9c67-abc0fdd85fbe` | `2001f221-33be-4e13-9606-d73d37938c04` | `zai.glm-5.3-low-thinking` | `$3.98` | **`JOB_SUCCESS`** — Distil `llm-as-a-judge=0.5667`, `ref_free=0.8351`; Determ: `valid=161/171`, `fixes=3.678`, `complete=48/171 (28.1%)`, `safety=97/171 (56.7%)`, `crit_recall=96/122 (78.7%)`. Noise gap `0.0029`. |
| `2026-11-28T22:18:40Z` | **Row 1 Keyword Rules (Set A)** | `distil/set_a_baselines/keyword_rules_report.json` | — | `eval/baselines/keyword_rules.py` | `$0.00` | `valid=171/171`, `fixes=4.953`, `empty_form=8.187`, `complete=1/171 (0.58%)`, `safety=54/171 (31.6%)`, `crit_recall=34/122 (27.9%)`. |
| `2026-11-28T22:24:33Z` | **Row 7 Gemini (`gemini-3.8-flash`, Set A, R1 prompt)** | `distil/set_a_baselines/gemini_report.json` | — | `eval/eval_gemini.py` | API | `valid=165/171 (96.5%)`, `fixes=2.819`, `complete=48/171 (28.1%)`, `safety=103/171 (60.2%)`, `crit_recall=89/122 (73.0%)`, `p50=8.76s / p95=37.0s`. |
| `2026-11-28T22:23:19Z` | **DS2 Root (Round-2 Prompt)** | `57479613-e4f7-41fc-aaa2-86aeaf5da06a` | — | `distil/ds2/config.yaml` | `$0.00` | **`JOB_SUCCESS`** — Same 28 gold train + 171 Set A test, with 5 crisp convention rules added to `task_description`: (1) always output all 10 keys incl. empty `{}`, (2) `evacuation` only when explicitly leaving/stuck, (3) `mobility=unknown` unless walking/stairs stated, (4) `information` only for factual questions, (5) ventilator battery ≠ `breathing`. |
| `2026-11-28T22:23:24Z` | **Teacher Eval Round 2a** | `bd841b18-2dba-47ed-8f40-5b5974df5c98` | `57479613-e4f7-41fc-aaa2-86aeaf5da06a` | `zai.glm-5.3-low-thinking` | `$3.98` | **`JOB_SUCCESS`** — Distil `llm-as-a-judge=0.5778`, `ref_free=0.8632`; Determ: **`valid=171/171 (100%)`**, **`fixes=1.684`** (cut in half from `3.421`!), `complete=37/171 (21.6%)`, `safety=104/171 (60.8%)`, `crit_recall=105/122 (86.1%)`. |
| `2026-11-28T22:23:26Z` | **Teacher Eval Round 2b** | `2fe601a1-dce9-493b-a162-854c008797f2` | `57479613-e4f7-41fc-aaa2-86aeaf5da06a` | `zai.glm-5.3-low-thinking` | `$3.98` | **`JOB_SUCCESS`** — Distil `llm-as-a-judge=0.5901`, `ref_free=0.8632`; Determ: `valid=169/171 (98.8%)`, `fixes=2.094`, `complete=37/171 (21.6%)`, `safety=101/171 (59.1%)`, `crit_recall=104/122 (85.2%)`. **PROMPT FROZEN ON DS2!** |

---

## Set A 20-Row Manual Inspection Notes (`2026-11-28T22:17Z`)
- **Quality:** Very high realism across all 5 languages (self-correcting Arabic voice transcript, Cyrillic + German Hinterhaus/OG code-switching, Turkish without diacritics, hypoglycemia/pet/neighbour traps).
- **Deterministic Purifier Catch:** Caught 2/173 invalid rows (`line 138` urgency=0 violation, `line 146` `'bedbound'` placed inside `medical` instead of `mobility`), proving the value of `eval/audit_data.py`!
- **Observation to check against Teacher Eval predictions:** On 3 English rows (`[17]`, `[18]`, `[19]`), phrases like `"food ok, water also ok"` / `"food is fine and water bottles enough"` were omitted instead of labelled `food: "no", water: "no"`. Check Teacher Eval predictions on `5f1085e7` / `fbcdb86d` — if the teacher outputs `"no"` consistently there, we confirm our negation convention is clear (or sharpen `"food is fine / water ok -> no"` in one line if needed before freezing prompt & launching smoke 128 + R1a/R1b!).
| `2026-11-28T22:28:21Z` | **Smoke Train (128 rows, DS2)** | `48d74bac-c53a-43d3-968d-e651f7a75df9` | `57479613-e4f7-41fc-aaa2-86aeaf5da06a` | `distil/configs/config-smoke-128.yaml` | `$0.24` (`11,813` tok) | **`JOB_SUCCESS`** — 168 total rows (28 gold + 140 gen); **`audit_data=168/168 (100.0%)`**, **`check_leakage=0/168`**. All 5 langs & urgencies 0..3 well covered; Round-2 rules (negations, hypoglycemia, neighbour, voice self-correction) followed cleanly! |
| `2026-11-28T22:33:53Z` | **Full Train Gen Attempt 1 (1,500 rows)** | `23fcade2-ec6c-4c7f-bb39-21919f2a32f6` | `57479613-e4f7-41fc-aaa2-86aeaf5da06a` | `distil/ds2/config.yaml` | `$2.77` *(refunded)* | `JOB_FAILURE` (transient platform `Internal Server Error` before logs). |
| `2026-11-28T22:39:49Z` | **Full Train Gen Attempt 2 (1,500 rows, DS2)** | `20306ce6-7520-481f-9dc6-fdd694770ab0` | `57479613-e4f7-41fc-aaa2-86aeaf5da06a` | `distil/ds2/config.yaml` | `$2.77` (`138,429` tok) | **`JOB_SUCCESS`** — Generated 1,541 total rows (`~85%` LLM validation acceptance). |
| `2026-11-28T22:56:27Z` | **Purified DS2-R1 Upload** | `b51c49b4-e5e8-479c-8b14-8e6728dba6aa` | `20306ce6-7520-481f-9dc6-fdd694770ab0` | `distil/ds2_r1_purified/` | `$0.00` | **`JOB_SUCCESS`** — Deterministic purification kept **1,533/1,541 (99.5%)**, rejected 8 clinical errors, **0 leakage** against stage cards & sealed Suite D! Urgencies `{0:136, 1:328, 2:383, 3:686}`. |
| `2026-11-28T22:57:00Z` | **R1a SLM Train (`Qwen3.5-2B`)** | `e71ab5a0-1ccd-451e-a82b-7c809a9347aa` | `b51c49b4-e5e8-479c-8b14-8e6728dba6aa` | `distil/ds2/config.yaml` | `$0.11` (`411,304` tok) | **`JOB_SUCCESS`** — Distil `llm-as-a-judge`: Base `0.0526` → **Tuned `0.5591` (>10.6× lift!)**, `ref_free`: `0.0731` → **`0.7632`**. Determ Set A: `valid=168/171 (98.25%)`, **`fixes=2.649`** (beats Gemini `2.819`!), `complete=27/171 (15.8%)`, **`safety=104/171 (60.8%)`** (ties Teacher `GLM-5.3`!), `crit_recall=90/122 (73.8%)`, `not_said=0.374/msg` (lower hallucination than Gemini `0.480` & Teacher `0.637`!). Weakest slices for R2: `tr` (`fixes=3.41`, `crit=18/30`), `uk` (`fixes=2.19`, `safety=54.8%`), `elderly_frail` (21×), `mobility` (40×), critical recall. |
| `2026-11-28T23:33:29Z` | **R1a `Q4_K_M` GX10 Eval (Set A, Rows 4a & 4b)** | `r1a-qwen35-2b-Q4_K_M.gguf` (`1.2G`) | `e71ab5a0-1ccd-451e-a82b-7c809a9347aa` | `llama.cpp b12774` CUDA `-c 4096` | `$0.00` | **BOTH Free & `json_schema`: `valid=171/171 (100.0%!)`, `fixes=1.830` `[1.62, 2.05]`, `complete=32/171 (18.7%)`, `safety=108/171 (63.16%!)` (BEATS Teacher `60.8%` & Gemini `60.2%`!), `crit_recall=96/122 (78.7%)`, `not_said=0.363/msg`, `p50=447ms / p95=535ms`!** SHA-256: `ca3db8765a0dbc5db64c0bfcd587bf8c980d7897e5e0816adc5e7a322871f8e8`. |
| `2026-11-28T22:57:04Z` | **R1b SLM Train (`Qwen3.5-0.8B`)** | `e3a987c9-3c2d-4890-b89f-09529f0c6242` | `b51c49b4-e5e8-479c-8b14-8e6728dba6aa` | `distil/configs/config-r1b-0.8b.yaml` | `$0.05` (`411,304` tok) | Training & eval complete (`Base 0.0018 -> Tuned 0.5187` [295× lift!], `ref_free 0.0041 -> 0.7205`); finalizing upload. |
| `2026-11-28T22:42:36Z` | **R2 Rare-Key Gold Seeds (10 rows)** | `distil/r2_rare_seeds.jsonl` | — | `distil/build_r2_rare_seeds.py` | `$0.00` | Ready for R2 aimed top-up (`burns`, `fire`, `electrical`, `water`, `violence`, `mental_crisis`, `trapped`, `courtyard`, `basement -1`, `>15` people, hypoglycemia, hypothermia, cardiac). `10/10` audit, `0` leakage. |
| `2026-11-28T22:59:40Z` | **R3 Random Control Gen (600 rows)** | `4132c218-671a-4044-beb6-fcdc24b8e20b` | `57479613-e4f7-41fc-aaa2-86aeaf5da06a` | `distil/configs/config-r3-random-600.yaml` | `$1.11` (`55,371` tok) | **`JOB_SUCCESS`** — Purified **682/685 (99.6%)**; **`eval/check_leakage.py` caught & blocked a real cross-script Olena insulin-pen clone at line 420!** Exact 600 fresh rows merged onto R1 (`2,133` total). |
| `2026-11-28T23:19:03Z` | **R3 Random Control Dataset Upload** | `704b1b93-1166-4902-a3bd-4717ceed8dd5` | `4132c218-671a-4044-beb6-fcdc24b8e20b` | `distil/ds2_r3_random/` | `$0.00` | **`JOB_SUCCESS`** — `1,533 R1 + 600 random = 2,133` rows, `0` leakage. |
| `2026-11-28T23:19:09Z` | **R3 Random Control SLM (`Qwen3.5-2B`)** | `8adf5cb4-4dd7-41b3-a6aa-45d547ffc648` | `704b1b93-1166-4902-a3bd-4717ceed8dd5` | `distil/ds2/config.yaml` | `$0.15` (`576,078` tok) | **LAUNCHED** (Causal control: identical `Qwen3.5-2B`, prompt, schema, 2 epochs, `2,133` rows). |
| `2026-11-28T23:18:09Z` | **R2 Aimed Gen (600 rows)** | `4eddea6a-4c82-4176-893c-2379ac1fdb8b` | `57479613-e4f7-41fc-aaa2-86aeaf5da06a` | `distil/configs/config-r2-aimed-600.yaml` | `$1.11` (`55,371` tok) | **`JOB_SUCCESS`** — Purified **652/659 (98.9%)**, rejected 7 bugs (`6 CLINICAL`, `1 SCHEMA`), `0` leakage. |
| `2026-11-28T23:28:38Z` | **R2 Aimed Dataset Upload** | `247c7b76-2474-4f89-8598-a9579a9c30b7` | `4eddea6a-4c82-4176-893c-2379ac1fdb8b` | `distil/ds2_r2_aimed/` | `$0.00` | **`JOB_SUCCESS`** — `1,533 R1 + 10 rare + 590 aimed = 2,133` rows (exact 1-to-1 match with R3!), `0` leakage. |
| `2026-11-28T23:28:48Z` | **R2 Aimed SLM (`Qwen3.5-2B`)** | `7d2ef0f9-2bbd-4ac6-9968-cd7d497db523` | `247c7b76-2474-4f89-8598-a9579a9c30b7` | `distil/ds2/config.yaml` | `$0.15` (`584,540` tok) | **LAUNCHED** (Causal treatment: targeted at `tr`/`uk`, `elderly_frail`, `mobility`, critical recall, rare keys). |

---

## Next Immediate Commands (Once Set A `d38f01b9-f42a-45ea-83f7-f637a6cea35d` Reaches `JOB_SUCCESS`)

1. Check status:
   ```bash
   distil dataset status d38f01b9-f42a-45ea-83f7-f637a6cea35d --output json
   ```
2. Download & deterministically audit Set A (`test.jsonl`) + inspect 20 rows:
   ```bash
   distil dataset download --destination distil/set_a_raw d38f01b9-f42a-45ea-83f7-f637a6cea35d
   PYTHONPATH=. /Users/ansorjonjuraev/distilllabshack/.venv/bin/python -m eval.audit_data distil/set_a_raw/test.jsonl --extra-quarantine stage/space.jsonl --out-clean distil/set_a_clean.jsonl --out-rejected distil/set_a_rejected.jsonl --canonicalize
   ```
3. Price & launch 2× Teacher evaluations in parallel (noise check):
   ```bash
   distil teacher-evaluation create-from-dataset --dry-run --output json d38f01b9-f42a-45ea-83f7-f637a6cea35d
   distil teacher-evaluation create-from-dataset --output json d38f01b9-f42a-45ea-83f7-f637a6cea35d
   distil teacher-evaluation create-from-dataset --output json d38f01b9-f42a-45ea-83f7-f637a6cea35d
   ```
4. Freeze prompt/schema (max 1 round of fixes if systematic convention gap appears) → launch 128-row smoke (`config-smoke-128.yaml`, `$0.24`) → 1,500-row train gen → `eval/audit_data.py` purification → launch R1a (`Qwen3.5-2B`) + R1b (`Qwen3.5-0.8B`) in parallel!
