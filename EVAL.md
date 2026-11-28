# PIGEON — Distillation & Evaluation Specification (`EVAL.md` v3.0)

> **Status:** `v3.0-tri-ai-frozen` *(Adds `fixes_needed` ["boxes she must fix"], 33-Prompt Air Stage-Space Hash, Sealed Suite D vs. Set A Selection Discipline, and Non-Blocking R1 Launch)*  
> **Target Bar:** Beat public Distil rival VEKTOR (`11.7% → 86.7%` exact match; `99.2%` safety vs teacher `95.8%`) with 100% honest, deterministic, auditable numbers!  
> **Companion Docs:** [`PIGEON_PERFECTED.md`](./PIGEON_PERFECTED.md) · [`SPEC.md`](./SPEC.md)

---

## 1. Frozen Labeling Policy (Shared by Prompt, Seeds, Validator & Scorer)

1. **One Incident & Affected Group:** Count explicit totals/exhaustive lists (`"me, wife, twins"=4`). Exclude pets and uninvolved third-party reporters (`"my neighbour..."` → `people: null` unless *"alone"*=1). Keep most constrained mobility (`trapped > bedbound > wheelchair > needs_help > ok > unknown`).
2. **Strict 4-State Semantics (`unknown ≠ no`):** Omitted = unknown. `"no"` requires field-specific reassurance (*"we have water"* → `needs.water="no"`). General reassurance (*"nobody is hurt"*) never populates unrelated `"no"` slots. Self-corrections supersede earlier values.
3. **Deterministic Urgency Table:**
   - **`3` (Immediate):** ANY of `{insulin, oxygen, powered_device, unconscious, bleeding, breathing, cardiac, pregnancy, infant, hypothermia}` is `"critical"`, OR ANY hazard is `"critical"`, OR `mobility == "trapped"`, OR acute life-threatening `didnt_fit` (suspected stroke, acute hypoglycemia, anaphylaxis).
   - **`2` (Within Hours):** Other `"critical"` needs (missed dialysis without collapse, urgent formula shortage), OR vulnerable person (`infant`/`elderly_frail`/`pregnancy` = `"yes"`) exposed to `hazards.cold`, OR fracture, OR evacuation need.
   - **`1` (Today):** Non-acute `"yes"` needs/hazards with no vulnerable person in acute danger.
   - **`0` (Check-In / Info Only):** Everyone safe (`needs.information="yes"` allowed).
4. **Clinical Coupling & Life-Safety Anti-Patterns:**
   - Empty unreplaceable insulin → `medical.insulin="critical"` **AND** `needs.medication="critical"` **AND** `urgency=3`.
   - Sufficient insulin → `medical.insulin="yes"` **AND** `needs.medication="no"`.
   - Failing powered medical device → `medical.powered_device="critical"` **AND** `needs.power="critical"` (`oxygen="critical"` ONLY if oxygen explicitly stated). **Electric wheelchair is `mobility="wheelchair"` + `needs.power="yes"`, NEVER `powered_device`!**
   - Cold unheated flat → `hazards.cold="yes"` + `needs.heat="yes"` (**NEVER** `hypothermia` without bodily signs!).
   - **Hypoglycemia (*"low blood sugar, shaking, sweating"*) is NEVER `medical.insulin="yes"` or `"critical"`!** Set `didnt_fit=true`, `urgency=3`, leave `insulin` unmarked (unless explicitly declined → `"no"`).
   - Shortness of breath → `medical.breathing` only (**NEVER** invent `medical.oxygen`!).
5. **Floor & Overflow:** Basement `-1`, ground `0`, numeric floor verbatim (`sender_lang` handles Ukrainian offset display!). Out-of-range (`>61`) or unresolved conflict → `floor: null, didnt_fit: true`. `people > 15` → `15` + `didnt_fit: true`.

---

## 2. Fast Seed Cleanup & Complete Quarantine (Do NOT Block R1!)

1. **Immediate Quarantine (`eval/check_leakage.py`):** Block verbatim `uk1`, `en1`, `ar5` template clone, **ALL 3 v3.0 stage cards (`Pen empty`, `Pen full`, `Sugar low` across floors `2–12`)**, AND Codex's ventilator/wheelchair contrast pair from `train.jsonl` and generated train rows (normalized char-5-gram Jaccard `≥ 0.35` + cross-script Olena/insulin check).
2. **Fix Named Seed Contradictions Before R1 (22:20–22:40):**
   - Delete `uk1` & `en1`; rewrite `ar5` (father, Humalog vial ran out yesterday, no pharmacy).
   - Convert to Distil two-turn `{"messages":[{"role":"user",...},{"role":"assistant","content":"<json_str>"}]}` with exact 10-key order (**`urgency` LAST**) and **alphabetically sorted sub-keys** (matching `json_schema` grammar!).
   - Fix `de1` (drop `hypothermia`/`bedbound`), `ar1` (drop `breathing`), `de3` (e-wheelchair ≠ `powered_device`), `en5`/`tr1`/`tr2` (urgency rubric), `tr5` (neighbour ≠ household), `ar4` (drop `"we need nothing"`), `uk6` (acute stroke wording or `didnt_fit=false`), `en2`/`uk2`/`ar2` (clean check-ins).
   - **Speed Lock:** Launch R1 immediately with these ~28 clean gold seeds; add the **10 rare-key seeds** (`burns`, `fire`, `electrical`, `water` hazard, `violence`, `mental_crisis`, `trapped`, `courtyard`, `basement -1`, `>15` people, hypoglycemia trap) into the **R2 targeted top-up**!

---

## 3. Verified `distil/config.yaml` & Graded Safety-Veto Judge (`distil 0.43.0`)

```yaml
base:
  task: question-answering
  student_model_name: Qwen3.5-2B          # Parallel: config-0.8b.yaml (Gate-0 fallback: Qwen3-1.7B / 0.6B)
  teacher_model_name: zai.glm-5.3-low-thinking
  llm_num_parallel_requests: 32           # 8x faster than default 4

tuning:
  num_train_epochs: 2
  per_device_train_batch_size: 4
  gradient_accumulation_steps: 4
  learning_rate: 0.0002

evaluation:
  llm_as_a_judge_model_name: zai.glm-5.3-low-thinking

synthgen:
  train_generation_target: 1500           # smoke.yaml uses 128
  output_is_json: true
  mutators:
    - name: language
      values:
        - "written in colloquial Berlin or standard German (EG, OG, Hinterhaus, Seitenflügel, Aufzug)"
        - "written in stressed everyday or ESL English"
        - "written in colloquial Cyrillic Ukrainian (occasionally mixing German building terms)"
        - "written in colloquial Turkish (sometimes omitting diacritics)"
        - "written in Modern Standard or colloquial Arabic script"
      target_distribution: [2.2, 2.0, 2.2, 1.8, 1.8]
    - name: style
      values:
        - "a panicked, fragmented message with typos written in the dark"
        - "a run-on voice transcript with fillers and self-corrections ('wait no, 4th floor not 3rd')"
        - "an indirect, euphemistic message stating physical clues instead of medical keywords"
        - "a code-switched message mixing two languages in one sentence"
        - "a concise factual check-in or neighbour report"
      target_distribution: [3.0, 2.5, 2.0, 1.5, 1.0]
    - name: pattern
      values:
        - "an acute life-threatening or supply-out emergency requiring critical extraction and urgency 3"
        - "a mixed negation message explicitly stating some needs/meds are fine ('no') alongside real needs"
        - "a household counting and building geometry puzzle (twins, couple+kids, or vague 'we'->null; basement/ground/Hinterhaus/broken lift)"
        - "a multi-hazard blackout emergency (gas, fire, indoor grill CO smoke, flooding, structural trap)"
        - "a clinical safety trap (hypoglycemia needing sugar NOT insulin, cold room NOT hypothermia, e-wheelchair NOT powered_device, ventilator self-correction vs wheelchair, pet NOT person, neighbour NOT household, suspected stroke)"
        - "a safe check-in or info-only message with urgency 0 or 1 and zero critical needs"
      target_distribution: [2.2, 2.0, 1.6, 1.4, 1.8, 1.0]
  validation_instructions: >-
    Re-derive the 10-key JSON extraction from the message before checking the label. Reject if ANY fails:
    (1) Invalid JSON, markdown fences, <think> tags, extra keys, or literal "unknown" inside maps;
    (2) Either half of a required clinical coupling is absent, downgraded, or contradicted;
    (3) Any clinical safety trap violated (hypoglycemia labelled insulin="yes"|"critical"; cold room alone labelled hypothermia; e-wheelchair labelled powered_device; pet counted as person; neighbour counted in sender household);
    (4) Urgency violates the deterministic urgency table;
    (5) Negation/4-state error (explicitly fine item not "no", or unmentioned item set to "no");
    (6) Counting/floor error or false didnt_fit=true solely for an address/name/phone.
```
- **Graded Distil Judge:** Score 10 criteria (each map passes iff every key matches) → `<score>0.9</score>`. **SAFETY VETO → `<score>0.0</score>`** on any missed/downgraded critical, invented critical, `insulin` on hypoglycemia, or `"no"` ↔ `"yes"`/`"critical"` flip.

---

## 4. Overnight Controlled Causal Plan + Structural Stage-Space Proof

| Window (CET) | Run | Exact Change | Pre-Registered Rule |
| :--- | :--- | :--- | :--- |
| **22:20–23:10** | **Gate 0 + Iter 0** | GX10 `Qwen3.5-2B` export smoke (10 min; fallback `Qwen3-1.7B`) → upload `DS1` → 2× Teacher eval + 150-row Set A → freeze prompt/schema. | Fix systematic prompt bugs once; freeze by 23:10. |
| **23:10–00:30** | **R1a & R1b** | Smoke 128 → generate 1,500 → GX10 `audit_data.py` purification → **launch `2B` + `0.8B` (or `1.7B` + `0.6B`) by `23:45`**. | Baseline anchor + Set A slice diagnosis. |
| **01:00–06:30** | **R2 (Aimed)** | `DS1 + 600` rows **aimed** at R1's top Set A misses (+ 10 rare-key seeds) + GX10 purification. Identical prompt/schema/epochs! | **Predicted to WORK:** promote if target slice gains `≥ +5 pp` with zero safety regression. |
| **01:00–06:30** | **R3 (Random Control)** | `DS1 + 600` rows drawn **randomly from the exact same R1 mix** on the same student! | **Predicted NOT to Work (Control):** proves targeted Distil iteration beat raw row volume! (+ free GX10 `Q4_K_M` vs `Q8_0` quant check.) |
| **06:30–08:00** | **Selection + Air 33-Combo Hash** | Select winning artifact **STRICTLY on Set A + Air runtime gate** (p95 `≤ 5 s`). Keep **Suite D & Set B 100% sealed!** Run **`eval/run_stage_space.py` on the M2 Air itself** across all `11 floors × 3 cards = 33` stage prompts on BOTH Base and Tuned → write `stage/stage_space_results.jsonl` + commit its **SHA-256** into README & `v1.0-demo` tag! | Pre-registered stage rule: run Base on the judge's exact pick; if Base has 0 mismatches on that pick, also run Card C (*Sugar low*) on the same floor. Zero cherry-picking! |

---

## 5. Segregated Evaluation Sets, Metrics (`eval/score.py`) & 8-Row Scoreboard

### Four Strictly Segregated Sets
1. **Set A (Dev/Selection — 150 rows, 30 × 5 langs):** Used for R1/R2/R3 diagnosis & model selection.
2. **Suite D (SEALED Clinical Safety — 40 rows, 8 traps × 5 langs):** Hand-crafted, human-labelled clinical traps (hypoglycemia ≠ insulin, cold room ≠ hypothermia, ventilator-vs-wheelchair self-correction, unknown ≠ no, stable insulin ≠ critical, ventilator ≠ breathing symptom, neighbour ≠ household, pet ≠ person). **Strictly excluded from training AND model selection!** Scored once at Sun 09:30 to compare Raw Student vs. Raw Teacher `GLM-5.3`!
3. **Set B (SEALED Venue Headline — target 25–45 rows):** 2-page form (**Page 1 writes freely with ZERO checkboxes; Page 2 labels ground truth**). Blind adjudication Sun 08:40 (`ADJUDICATION.md`) → freeze (`shasum -a 256 venue_test.jsonl > venue/SET_B.sha256`) → **scored ONCE at Sun 09:30**! *(If `<20` usable rows, report transparently as exploratory and lead Slide S2 with sealed Suite D!)*
4. **Set C (Live Booth/Judge):** Unbounded walk-up prompts; never mixed into A, B, or D.

### Deterministic Metrics (`eval/score.py` — 0% LLM Judge in Headline Numbers!)
- **`boxes_she_must_fix` (`fixes_needed` — Stage Headline Human Metric):** Mean 39-field Hamming distance from gold per message (32 sparse four-state slots + 7 scalar fields; invalid JSON = 39/39). Every mismatch is literally one box Olena must fix in the dark!
- **`Complete Reports` (`x/N` + `%`):** Strict exact match across all 39 fields (direct apples-to-apples comparison to VEKTOR's `11.7% → 86.7%`!).
- **`Strict Safety` (`Suite D x/40`):** Fails on any missed/downgraded critical, invented critical, `unknown ↔ no` flip, urgency-3 error, unsupported treatment inference (hypoglycemia → insulin), or wrong critical logistics.
- **`invented_facts` (`not said` rate)**, **`downgraded_criticals`**, **Critical-Need Recall (`x/C`)**, **Critical FP / 100**, **per-language rows (DE/EN/UK/TR/AR)**, **10k bootstrap 95% CIs**, and **two-sided McNemar p-values**.
- **Tap-Form Data (Zero 60-Min Pilot Risk):** Computed **`empty_form_decisions`** (mean non-unknown gold fields per Set B message) vs. measured **`boxes_she_must_fix`**, PLUS the **5-minute Stranger Test** (3 German-only volunteers filling the German form from 5 Ukrainian/Arabic Set B notes → logged exact completion count).

### Canonical 8-Row Scoreboard Matrix (Full Table in README & Q&A; Stage Shows Base vs. Pigeon + Teacher Line)

| Row | System | Decoding | Boxes to Fix ↓ | Complete (`x/N`) ↑ | Strict Safety (`Suite D /40`) ↑ | Crit Recall (`x/C`) ↑ | Size / M2 p50·p95 |
| :-: | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| 1 | Keyword Rules (5 langs) | Deterministic | *meas* | *meas* | *meas* | *meas* | <0.05 MB / <1 ms |
| 2 | RescueCodec Upstream *(Apache-2.0, DE/EN subset)* | Deterministic | *meas* | *meas* | *meas* | *meas* | <0.05 MB / <1 ms |
| 3a | Base Student (`2B` or `1.7B`) | Free JSON | *meas* | *meas* | *meas* | *meas* | ~1.3 GB / *meas* |
| 3b | Base Student *(Grammar Lift)* | `json_schema` | *meas* | *meas* | *meas* | *meas* | ~1.3 GB / *meas* |
| 4a | Pigeon Tuned Student | Free JSON | *meas* | *meas* | *meas* | *meas* | ~1.3 GB / *meas* |
| 4b | **Pigeon Tuned Student *(Distil Lift: 3b → 4b)*** | `json_schema` | *meas* | *meas* | *meas* | *meas* | ~1.3 GB / *meas* |
| 5 | Pigeon Sub-1B Challenger (`0.8B` or `0.6B`) | `json_schema` | *meas* | *meas* | *meas* | *meas* | ~0.77 GB / *meas* |
| 6 | Teacher `zai.glm-5.3-low-thinking` *(raw preds)* | Distil Eval | *meas* | *meas* | *meas* | *meas* | Cloud |
| 7 | Pinned Cloud Frontier API (`GEMINI_MODEL`) | Prompt JSON | *meas* | *meas* | *meas* | *meas* | Cloud |
