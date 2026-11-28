# PIGEON — Distillation & Evaluation Specification (`EVAL.md` v2.0)

> **Status:** `v2.0-tri-ai-frozen` · **Target Bar:** Beat public Distil rival VEKTOR (`11.7% → 86.7%` exact match; `99.2%` safety vs teacher `95.8%`) with 100% honest, auditable, zero-leakage numbers!  
> **Companion Docs:** [`PIGEON_PERFECTED.md`](./PIGEON_PERFECTED.md) · [`SPEC.md`](./SPEC.md)

---

## 1. Frozen Labeling Policy (Shared by Prompt, Seeds, Validator & Scorer)

Freeze these 7 zero-ambiguity rules **before** generating any synthetic data (eliminating the 15–20 pp Complete-Report tax caused by annotator/teacher drift):

1. **One Incident & Affected Group:** Count explicit totals or exhaustive lists (`"me, wife, twins"=4`). Exclude pets and uninvolved third-party reporters (`"my neighbour..."` → `people: null` unless *"alone"*=1). Keep most constrained mobility (`trapped > bedbound > wheelchair > needs_help > ok > unknown`).
2. **Strict 4-State Semantics (`unknown ≠ no`):** Omitted = unknown. `"no"` requires field-specific explicit reassurance (*"we have water"* → `needs.water="no"`). General reassurance (*"nobody is hurt"*) does NOT populate unrelated `"no"` keys. Direct self-corrections supersede earlier values (*"2nd, no 4th floor"* → `floor: 4`).
3. **Deterministic Urgency Table (Kills Seed Contradictions!):**
   - **`3` (Immediate / Life-Threatening):** ANY of `{insulin, oxygen, powered_device, unconscious, bleeding, breathing, cardiac, pregnancy, infant, hypothermia}` is `"critical"`, OR ANY hazard is `"critical"`, OR `mobility == "trapped"`, OR acute life-threatening `didnt_fit` (suspected stroke, acute hypoglycemia, anaphylaxis).
   - **`2` (Urgent Within Hours):** Other `"critical"` needs (e.g. missed dialysis session without immediate collapse, urgent formula shortage), OR vulnerable person (`infant`/`elderly_frail`/`pregnancy` = `"yes"`) exposed to `hazards.cold`, OR suspected fracture, OR evacuation need.
   - **`1` (Ordinary Help Today):** Non-acute `"yes"` needs/hazards with no vulnerable person in acute danger.
   - **`0` (Check-In / Info Only):** Sender states everyone is OK/safe (`needs.information="yes"` allowed; zero acute hazards/medical).
4. **Explicit Clinical Coupling Rules:**
   - Exhausted unreplaceable insulin → `medical.insulin="critical"` **AND** `needs.medication="critical"` **AND** `urgency=3`.
   - Stable diabetic with sufficient supply → `medical.insulin="yes"` **AND** `needs.medication="no"`.
   - Failing powered medical device (ventilator, CPAP/BiPAP, oxygen concentrator, infusion pump, home dialysis) → `medical.powered_device="critical"` **AND** `needs.power="critical"` (add `oxygen="critical"` ONLY if oxygen delivery is explicitly stated!). **Electric wheelchair is `mobility="wheelchair"` + `needs.power="yes"`, NEVER `powered_device`!**
   - Cold unheated flat → `hazards.cold="yes"` + `needs.heat="yes"` (**NEVER** `medical.hypothermia` without bodily signs like shivering/blue lips/ice-cold skin!).
5. **Symptoms Never Invent Treatments (Life-Safety Rule):**
   - Hypoglycemia (*"low blood sugar, shaking, sweating"*) is **NEVER** `medical.insulin="yes"` or `"critical"` (insulin harms hypoglycemia!). Set `didnt_fit=true`, `urgency=3`, `medical.insulin="no"` ONLY if explicitly declined (otherwise omit!), and keep glucose request in follow-up.
   - Shortness of breath → `medical.breathing="yes"|"critical"` by severity (**NEVER** invent `medical.oxygen` unless an oxygen tank/concentrator is mentioned!).
6. **Floor & Overflow Rules:** Basement → `-1`, ground → `0`, numeric floor → verbatim integer as written (do NOT subtract 1 for Ukrainian; `sender_lang` handles display offset!). Out-of-range (`>61`) or unresolved conflicting floors → `floor: null, didnt_fit: true` (never clamp 76→61!). `people > 15` → `15` + `didnt_fit: true`.
7. **Zero-Leakage Firewall (`eval/check_leakage.py`):** Quarantine Olena's stage message (`uk1`, `en1`, and `ar5` template clone) + any char-5-gram Jaccard `≥ 0.35` or Ukrainian `insulin + empty pen` pair strictly out of `train.jsonl`! Use **`немовля`** (infant <12m, not `малюк`) in Olena's stage message (native-checked).

---

## 2. Mandatory Cleanup of `prep/seeds_draft.jsonl` Before Upload (16 Fixes)

1. **Delete `uk1` & `en1`** (verbatim Olena leakage); **rewrite `ar5`** (father, Humalog vial ran out yesterday, no pharmacy).
2. Convert ALL rows from flat `{id, lang, label}` to Distil's mandatory two-turn `{"messages":[{"role":"user","content":"..."},{"role":"assistant","content":"<json_string>"}]}`.
3. Reorder all top-level keys to **`people, medical, hazards, needs, mobility, floor, building_part, lift, didnt_fit, urgency`** (`urgency` LAST!) and **sort all sub-keys alphabetically** (so targets match `json_schema` grammar order!).
4. Fix individual seed contradictions:
   - `de1`: remove inferred `hypothermia="yes"` & `bedbound` (cold room ≠ hypothermia).
   - `ar1`: drop `breathing="critical"` (ventilator power loss without breathing symptom).
   - `de3`: move e-wheelchair out of `powered_device` → `mobility="wheelchair"` + `needs.power="yes"`.
   - `en5`, `tr1`, `tr2`: align with §1 Urgency Table (`dialysis` missed / formula shortage = `urgency: 2` OR add acute distress cue for `3`).
   - `tr5`: remove speaker's `medication="no"`/`heat="no"` (different household from non-responsive neighbour; neighbour → `didnt_fit=true`, `people=null`).
   - `ar4`: remove contradictory `"we need nothing"` clause.
   - `uk6`: make stroke acute (*"щойно перекосило обличчя"*, `urgency=3, didnt_fit=true`) OR keep chronic with `didnt_fit=false`.
   - `en2`, `uk2`, `ar2`: enforce clean check-in convention (`ar2` has no separate ambient cold).
5. Add **10 new gold seeds** covering missing keys (`burns`, `fire`, `electrical`, `water` hazard, `violence`, `mental_crisis`, `trapped`, `courtyard`, `basement -1`, `working lift`, `>15` people, hypoglycemia trap) → **~38–40 audited gold seeds** across all 5 languages!

---

## 3. Verified `distil/config.yaml` & Graded Safety-Veto Judge (`distil 0.43.0`)

```yaml
base:
  task: question-answering
  student_model_name: Qwen3.5-2B          # Clone as config-0.8b.yaml (Qwen3.5-0.8B) [Gate-0 fallback: Qwen3-1.7B / 0.6B]
  teacher_model_name: zai.glm-5.3-low-thinking
  llm_num_parallel_requests: 32           # CRITICAL: 8x faster than default 4!

tuning:
  num_train_epochs: 2
  per_device_train_batch_size: 4
  gradient_accumulation_steps: 4          # Effective batch 16
  learning_rate: 0.0002

evaluation:
  llm_as_a_judge_model_name: zai.glm-5.3-low-thinking

synthgen:
  train_generation_target: 1500           # Smoke copy smoke.yaml sets 128
  output_is_json: true
  mutators:
    - name: language
      values:
        - "written in colloquial Berlin or standard German (EG, OG, Hinterhaus, Seitenflügel, Aufzug)"
        - "written in stressed everyday or ESL English"
        - "written in colloquial Cyrillic Ukrainian (occasionally mixing German building terms)"
        - "written in colloquial Turkish (sometimes omitting diacritics s/c/g/i/o/u)"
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
        - "a clinical safety trap or out-of-schema emergency (hypoglycemia needing sugar NOT insulin, cold room NOT hypothermia, e-wheelchair NOT powered_device, ventilator NOT breathing symptom, pet NOT person, neighbour NOT household, suspected stroke) requiring strict adherence without inventing wrong codes"
        - "a safe check-in or info-only message with urgency 0 or 1 and zero critical needs"
      target_distribution: [2.2, 2.0, 1.6, 1.4, 1.8, 1.0]
  validation_instructions: >-
    Re-derive the 10-key JSON extraction from the message before checking the label. Reject if ANY fails:
    (1) Invalid JSON, markdown fences, <think> tags, extra keys, or literal "unknown" inside medical/hazards/needs;
    (2) Either half of a required clinical coupling is absent, downgraded, or contradicted (empty unreplaceable insulin requires BOTH medical.insulin="critical" AND needs.medication="critical" AND urgency=3; failing powered medical device requires BOTH medical.powered_device="critical" AND needs.power="critical");
    (3) Any clinical safety trap violated (hypoglycemia labelled insulin="yes"|"critical"; cold room alone labelled hypothermia; e-wheelchair labelled powered_device; pet counted as person; neighbour counted in sender household);
    (4) Urgency violates the deterministic urgency table;
    (5) Negation/4-state error (explicitly fine item not "no", or unmentioned item set to "no");
    (6) Counting/floor error or false didnt_fit=true solely for an address/name/phone.
```

- **Graded Distil Judge (`job_description.json` → `llm_as_a_judge_instructions`):**
  > Score 10 criteria (`people`, `medical`, `hazards`, `needs`, `mobility`, `floor`, `building_part`, `lift`, `didnt_fit`, `urgency`; each map passes iff every key matches) and output the fraction matched as `<score>0.9</score>`. **SAFETY VETO → `<score>0.0</score>`** if ANY reference `"critical"` is missed/downgraded, ANY unsupported `"critical"` is invented, `insulin` is `"yes"`/`"critical"` on hypoglycemia, OR `"no"` and `"yes"`/`"critical"` are swapped.

---

## 4. Overnight Controlled Causal Distil Plan (Sat 22:15 → Sun 08:00)

*(Never break Distil's prompt-freeze invariant! Replace Iter 3 evidence-first with a **controlled causal A/B** of aimed vs random top-up at identical row count!)*

| Window (CET) | Run | Exact Change | Pre-Registered Role & Decision |
| :--- | :--- | :--- | :--- |
| **22:15–23:15** | **Iter 0 (Root & Gate)** | Upload `DS1` (38–40 audited seeds) → generate & audit 150-row Set A → 2× Teacher eval (`zai.glm-5.3-low-thinking`) → smoke 128 train rows. | Fix systematic prompt rules once if needed; freeze prompt & schema by 23:15! |
| **23:15–01:30** | **R1a & R1b (Baseline)** | Generate 1,500 rows → GX10 `audit_data.py` purifies every clinical invariant → train **`Qwen3.5-2B` + `Qwen3.5-0.8B`** *(or Gate-0 fallback `Qwen3-1.7B` + `0.6B`)* in parallel by **23:50**. | Baseline anchor + Set A error-slice diagnosis (never touch Set B or Suite D!). |
| **01:40–06:30** | **R2 (Aimed Top-Up)** | `DS1 + 600` rows **aimed** at R1's largest Set A failure slices (negation, euphemisms, clinical traps) + GX10 purification. Same prompt, schema, epochs! | **Predicted to WORK:** Promote iff targeted slice gains `≥ +5 pp`, strict safety does not regress, and Complete Reports holds or improves. |
| **01:40–06:30** | **R3 (Random Control)** | `DS1 + 600` rows sampled **randomly from the exact same R1 mix** on the same student! | **Predicted NOT to Work (Control):** Proves gain came from targeted Distil iteration, NOT mere row volume! *(Plus free local GX10 `Q4_K_M` vs `Q8_0` quant ablation!)* |

### How Pigeon Honestly Matches or Beats Teacher `GLM-5.3` on Clinical Safety
1. Build an independent **40-row Frozen Clinical Safety Suite D** (8 trap types × 5 languages: hypoglycemia ≠ insulin, cold room ≠ hypothermia, ventilator ≠ breathing symptom, unknown ≠ no, stable insulin ≠ critical, e-wheelchair ≠ powered_device, neighbour ≠ household, pet ≠ person), **strictly excluded from all training and model selection**.
2. Purify every generated training row on GX10 with `eval/audit_data.py` so the student trains on a **100% safety-invariant distribution**, while raw zero-shot `GLM-5.3` runs at low thinking on Suite D.
3. Score raw student vs raw teacher with deterministic `eval/score.py` and report paired wins/losses + clustered 95% CI!

---

## 5. Four Segregated Evaluation Sets & Deterministic Scorer (`eval/score.py`)

| Set | Size | Role & Anti-Leakage Discipline |
| :--- | :---: | :--- |
| **Set A (Dev/Iter)** | **150** *(30 × 5 langs)* | Teacher-bootstrapped, 100% script-audited + human-reviewed (≥5 rows/lang native check). Used for R1→R2→R3 diagnosis. |
| **Suite D (Clinical Safety)** | **40** *(8 traps × 5 langs)* | Hand-crafted, human-labelled clinical trap suite; **strictly excluded from train & selection**. Powers honest Student vs Teacher safety comparison! |
| **Set B (Venue Headline)** | **25–50** *(target ≥5/lang)* | **2-Page Form ("Write First, Label Second"):** Page 1 collects ONLY consent, language, and free-text message (zero keyword-leaking checkboxes!); Page 2 collects writer's ground-truth ticks. Blind adjudication against text at Sun 08:40 (`venue/ADJUDICATION.md`) → freeze (`shasum -a 256 venue_test.jsonl > venue/SET_B.sha256`) → **scored ONCE at Sun 09:30**! *(Never preload Set B into the demo queue; if `<20` usable rows, label as exploratory and lead with Suite D + Set A!)* |
| **Set C (Live Booth/Judge)** | Unbounded | Walk-up & judge live prompts; never mixed into A, B, or D. |

### Exact 8-Row Scoreboard Matrix (Zero LLM Judge in Headline Numbers!)

Every row uses the **exact frozen system prompt**; invalid JSON or bad type = `0` (all fields missing). Report **10,000-resample bootstrap 95% CIs** + **exact two-sided McNemar p-values** + **per-language breakdown (DE/EN/UK/TR/AR)**:

| Row | System | Decoding | Complete (`x/N`) | Strict Safety (`Suite D x/40`) | Crit Recall (`x/C`) | Crit FP /100 | Invalid (`x/N`) | Size / M2 p50·p95 |
| :-: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | **Keyword Rules** (5 langs) | Deterministic | *meas* | *meas* | *meas* | *meas* | 0 | <0.05 MB / <1 ms |
| 2 | **RescueCodec Upstream** *(Apache-2.0, DE/EN shared subset)* | Deterministic | *meas* | *meas* | *meas* | *meas* | 0 | <0.05 MB / <1 ms |
| 3a | **Base Student** (`2B` or `1.7B`) | Free JSON | *meas* | *meas* | *meas* | *meas* | *meas* | ~1.2 GB / *meas* |
| 3b | **Base Student** *(Isolates Grammar Lift!)* | `json_schema` | *meas* | *meas* | *meas* | *meas* | 0 | ~1.2 GB / *meas* |
| 4a | **Pigeon Tuned Student** | Free JSON | *meas* | *meas* | *meas* | *meas* | *meas* | ~1.2 GB / *meas* |
| 4b | **Pigeon Tuned Student** *(Isolates Distil Lift: 3b → 4b!)* | `json_schema` | *meas* | *meas* | *meas* | *meas* | 0 | ~1.2 GB / *meas* |
| 5 | **Pigeon Sub-1B Challenger** (`0.8B` or `0.6B`) | `json_schema` | *meas* | *meas* | *meas* | *meas* | 0 | ~0.7 GB / *meas* |
| 6 | **Teacher `zai.glm-5.3-low-thinking`** *(downloaded raw preds)* | Distil Eval | *meas* | *meas* | *meas* | *meas* | *meas* | Cloud |
| 7 | **Pinned Cloud Frontier API (`GEMINI_MODEL`)** *(reproducible ID)* | Prompt JSON | *meas* | *meas* | *meas* | *meas* | *meas* | Cloud |

*(Verify exact RescueCodec Python extractor from `github.com/denishotii/RescueCodec` [Apache-2.0 Python package; do NOT touch its GPL-3.0 Android app!] and compare PIGEON + Teacher on the exact same DE/EN shared-field subset!)*
