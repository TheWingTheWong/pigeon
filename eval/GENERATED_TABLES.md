# PIGEON — Reproducible Evaluation Tables (Auto-Generated)

> Generated deterministically with **zero network calls** via `python3 eval/regenerate_tables.py` from committed JSON/JSONL artifacts.  
> **Hero Model:** `PIGEON R5b — Qwen3.5-4B Q4_K_M` (`2.55 GiB`, offline `llama.cpp b12774`, `SHA-256: 54eacaae4f89ed50...`, symlinked at `models/LOCKED_STAGE_WINNER.gguf`).  
> **Sealed Suite D SHA-256:** `eac1295b887c8b42bfd6ad0d905e92866ae9a862fb362af33f21cc3c64461dd5` (`N = 40`, 8 clinical traps × 5 languages, zero tuning).

---

## Table 1 — Headline Held-Out Sealed Suite D (`N = 40`, Zero Tuning)

| Model / Baseline | Runtime | Valid | Boxes to Fix (95% CI) ↓ | Complete Reports (95% CI) ↑ | Strict Safety (95% CI) ↑ | Crit Recall ↑ | Inv/msg ↓ | `p50` | McNemar vs Hero (`a–b`, exact `p`) | Artifact |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :--- |
| **PIGEON R5b (Qwen3.5-4B Q4_K_M, Hero)** | Offline 8 GB Air | `40/40` | `0.275` `[0.100, 0.475]` | `32/40 (80.0%)` `[67.5%, 92.5%]` | `38/40 (95.0%)` `[87.5%, 100.0%]` | `20/20 (100.0%)` | `0.100` | `5.53 s` | **HERO** | [`eval/scoreboard_final.json`](scoreboard_final.json) |
| Untuned Base Qwen3.5-4B Q4_K_M (`json_schema`) | Offline (GX10) | `40/40` | `20.075` `[17.200, 22.950]` | `0/40 (0.0%)` `[0.0%, 0.0%]` | `0/40 (0.0%)` `[0.0%, 0.0%]` | `20/20 (100.0%)` | `19.350` | `3.87 s` | Comp `32–0` (p=`4.66e-10`) · Safe `38–0` (p=`7.28e-12`) | [`eval/final_sweep_preds/suite_d/row3d_base_4b_report.json`](final_sweep_preds/suite_d/row3d_base_4b_report.json) |
| Untuned Base Qwen3.5-2B Q4_K_M (`json_schema`) | Offline 8 GB Air | `40/40` | `11.050` `[8.775, 13.500]` | `0/40 (0.0%)` `[0.0%, 0.0%]` | `8/40 (20.0%)` `[7.5%, 32.5%]` | `7/20 (35.0%)` | `9.000` | `3.50 s` | Comp `32–0` (p=`4.66e-10`) · Safe `30–0` (p=`1.86e-09`) | [`eval/scoreboard_final.json`](scoreboard_final.json) |
| Keyword Rules (5 langs) | Offline CPU | `40/40` | `1.250` `[0.875, 1.650]` | `14/40 (35.0%)` `[20.0%, 50.0%]` | `32/40 (80.0%)` `[67.5%, 92.5%]` | `16/20 (80.0%)` | `0.500` | `<1 ms` | Comp `20–2` (p=`0.0001`) · Safe `6–0` (p=`0.0312`) | [`eval/scoreboard_final.json`](scoreboard_final.json) |
| RescueCodec Upstream (DE/EN, `n=16`) | Offline CPU | `16/16` | `5.312` `[4.500, 6.125]` | `0/16 (0.0%)` `[0.0%, 0.0%]` | `6/16 (37.5%)` `[12.5%, 62.5%]` | `0/7 (0.0%)` | `0.688` | `8 ms` | — | [`eval/final_sweep_preds/suite_d/row2_rescuecodec/report.json`](final_sweep_preds/suite_d/row2_rescuecodec/report.json) |
| Teacher `zai.glm-5.3-low-thinking` | Cloud API | `40/40` | `0.650` `[0.350, 1.000]` | `25/40 (62.5%)` `[47.5%, 77.5%]` | `33/40 (82.5%)` `[70.0%, 92.5%]` | `20/20 (100.0%)` | `0.400` | — | Comp `8–1` (p=`0.0391`) · Safe `5–0` (p=`0.0625`) | [`eval/final_sweep_preds/suite_d/row6_teacher_glm53_report.json`](final_sweep_preds/suite_d/row6_teacher_glm53_report.json) |
| Cloud `gemini-4-hydrogen` (`json_schema`) | Cloud API | `40/40` | `0.050` `[0.000, 0.125]` | `38/40 (95.0%)` `[87.5%, 100.0%]` | `39/40 (97.5%)` `[92.5%, 100.0%]` | `20/20 (100.0%)` | `0.025` | `4.18 s` | Comp `1–7` (p=`0.0703`) · Safe `1–2` (p=`1.0000`) | [`eval/final_sweep_preds/suite_d/row7c_gemini_4_hydrogen_report.json`](final_sweep_preds/suite_d/row7c_gemini_4_hydrogen_report.json) |
| Cloud `gemini-4-neon` (`json_schema`) | Cloud API | `40/40` | `0.100` `[0.025, 0.200]` | `36/40 (90.0%)` `[80.0%, 97.5%]` | `37/40 (92.5%)` `[82.5%, 100.0%]` | `20/20 (100.0%)` | `0.075` | `8.41 s` | Comp `3–7` (p=`0.3438`) · Safe `3–2` (p=`1.0000`) | [`eval/final_sweep_preds/suite_d/row7b_gemini_frontier_report.json`](final_sweep_preds/suite_d/row7b_gemini_frontier_report.json) |
| Cloud `gemini-3.8-flash` (`json_schema`) | Cloud API | `40/40` | `0.125` `[0.025, 0.225]` | `35/40 (87.5%)` `[77.5%, 97.5%]` | `37/40 (92.5%)` `[82.5%, 100.0%]` | `19/20 (95.0%)` | `0.075` | `13.48 s` | Comp `2–5` (p=`0.4531`) · Safe `2–1` (p=`1.0000`) | [`eval/final_sweep_preds/suite_d/row7_gemini_report.json`](final_sweep_preds/suite_d/row7_gemini_report.json) |

> *Suite D Headline:* **Same-Size `4B Base → R5b 4B` 73× Distil Lift:** offline 2.55 GiB `PIGEON R5b` cuts boxes she must fix from **`20.075 → 0.275` (`73×`)**, raising strict safety from `0/40 (0.0%) → 38/40 (95.0%)` (McNemar **`38–0`, `p = 7.28e-12`**) and complete reports from `0/40 → 32/40 (80.0%)` (**`32–0`, `p = 4.66e-10`**) with **`20/20 (100.0%)` critical recall (`0` critical FPs)**. It also **beats its own Cloud Teacher `GLM-5.3`** (`0.275` vs `0.650` boxes, **`8–1` complete `p = 0.0391`**, **`5–0` safety `p = 0.0625`**), beats Keyword Rules (`p = 0.0001` / `0.0312`), and exceeds `gemini-4-neon` (`37/40 = 92.5%` safety) completely offline.

---

## Table 2 — Dev / Selection Set A (`n = 171`, `json_schema`, 10k Bootstrap CIs)

| Model / Baseline | Tier | Valid | Boxes to Fix (95% CI) ↓ | Complete Reports (95% CI) ↑ | Strict Safety (95% CI) ↑ | Crit Recall ↑ | Inv/msg ↓ | `p50` | McNemar vs Hero (`a–b`, exact `p`) | Artifact |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :--- |
| **PIGEON R5b (Qwen3.5-4B Q4_K_M, Hero)** | Offline (GX10) | `171/171` | `1.532` `[1.333, 1.737]` | `45/171 (26.3%)` `[19.9%, 33.3%]` | `125/171 (73.1%)` `[66.7%, 79.5%]` | `113/122 (92.62%)` | `0.292` | `934 ms` | **HERO** | [`eval/frontier_set_a/summary_matrix.json`](frontier_set_a/summary_matrix.json) |
| Teacher `zai.glm-5.3-low-thinking` (R2a) | Cloud API | `171/171` | `1.684` `[1.462, 1.912]` | `37/171 (21.6%)` `[15.8%, 28.1%]` | `104/171 (60.8%)` `[53.2%, 67.8%]` | `105/122 (86.07%)` | `0.637` | — | Comp `20–12` (p=`0.2153`) · Safe `34–13` (p=`0.0031`) | [`eval/frontier_set_a/summary_matrix.json`](frontier_set_a/summary_matrix.json) |
| Cloud `gemini-4-hydrogen` | Cloud API | `171/171` | `1.766` `[1.556, 1.994]` | `36/171 (21.1%)` `[15.2%, 27.5%]` | `108/171 (63.2%)` `[56.1%, 70.2%]` | `115/122 (94.26%)` | `0.544` | `5.52 s` | Comp `13–4` (p=`0.0490`) · Safe `28–11` (p=`0.0095`) | [`eval/frontier_set_a/gemini_4_hydrogen_score.json`](frontier_set_a/gemini_4_hydrogen_score.json) |
| Cloud `gemini-3.8-flash` (DS2) | Cloud API | `171/171` | `1.848` `[1.632, 2.070]` | `28/171 (16.4%)` `[11.1%, 22.2%]` | `107/171 (62.6%)` `[55.6%, 69.6%]` | `94/122 (77.05%)` | `0.485` | `10.30 s` | Comp `19–2` (p=`0.0002`) · Safe `33–15` (p=`0.0133`) | [`eval/frontier_set_a/gemini_3_8_flash_ds2_score.json`](frontier_set_a/gemini_3_8_flash_ds2_score.json) |
| Cloud `gemini-4-neon` | Cloud API | `171/171` | `1.865` `[1.655, 2.082]` | `31/171 (18.1%)` `[12.9%, 24.0%]` | `102/171 (59.6%)` `[52.6%, 67.2%]` | `117/122 (95.90%)` | `0.602` | `13.46 s` | Comp `16–2` (p=`0.0013`) · Safe `31–8` (p=`0.0003`) | [`eval/frontier_set_a/gemini_4_neon_score.json`](frontier_set_a/gemini_4_neon_score.json) |
| Cloud `gemini-4-carbon` | Cloud API | `171/171` | `1.883` `[1.667, 2.111]` | `32/171 (18.7%)` `[12.9%, 25.1%]` | `100/171 (58.5%)` `[50.9%, 65.5%]` | `114/122 (93.44%)` | `0.614` | `7.67 s` | Comp `15–2` (p=`0.0023`) · Safe `35–10` (p=`0.0002`) | [`eval/frontier_set_a/gemini_4_carbon_score.json`](frontier_set_a/gemini_4_carbon_score.json) |
| Cloud `gemini-4-argon` | Cloud API | `171/171` | `1.901` `[1.684, 2.117]` | `27/171 (15.8%)` `[10.5%, 21.6%]` | `94/171 (55.0%)` `[47.4%, 62.6%]` | `112/122 (91.80%)` | `0.655` | `4.81 s` | Comp `21–3` (p=`0.0003`) · Safe `41–10` (p=`1.47e-05`) | [`eval/frontier_set_a/gemini_4_argon_score.json`](frontier_set_a/gemini_4_argon_score.json) |
| Keyword Rules (5 langs) | Offline CPU | `171/171` | `4.953` `[4.655, 5.240]` | `1/171 (0.6%)` `[0.0%, 1.8%]` | `54/171 (31.6%)` `[24.6%, 38.6%]` | `34/122 (27.87%)` | `0.450` | — | — | [`distil/set_a_baselines/keyword_rules_report.json`](../distil/set_a_baselines/keyword_rules_report.json) |
| RescueCodec Upstream (DE/EN, `n=87`) | Offline CPU | `87/87` | `8.241` `[7.828, 8.655]` | `0/87 (0.0%)` `[0.0%, 0.0%]` | `29/87 (33.3%)` `[23.0%, 43.7%]` | `2/69 (2.90%)` | `0.621` | `13 ms` | — | [`distil/set_a_baselines/rescuecodec/report.json`](../distil/set_a_baselines/rescuecodec/report.json) |
| Untuned Base Qwen3.5-4B (`json_schema`) | Offline (GX10) | `171/171` | `21.187` `[19.930, 22.439]` | `1/171 (0.6%)` `[0.0%, 1.8%]` | `7/171 (4.1%)` `[1.2%, 7.0%]` | `99/122 (81.15%)` | `19.760` | `4.13 s` | — | [`distil/set_a_baselines/base_4b/report.json`](../distil/set_a_baselines/base_4b/report.json) |
| Untuned Base Qwen3.5-2B (`json_schema`) | Offline (GX10) | `171/171` | `15.801` `[14.526, 17.070]` | `3/171 (1.8%)` `[0.0%, 4.1%]` | `14/171 (8.2%)` `[4.7%, 12.9%]` | `50/122 (40.98%)` | `12.053` | `1.61 s` | — | [`distil/set_a_baselines/base_2b/report.json`](../distil/set_a_baselines/base_2b/report.json) |
| Untuned Base Qwen3.5-0.8B (`json_schema`) | Offline (GX10) | `171/171` | `27.982` `[27.368, 28.567]` | `0/171 (0.0%)` `[0.0%, 0.0%]` | `0/171 (0.0%)` `[0.0%, 0.0%]` | `12/122 (9.84%)` | `24.386` | `1.63 s` | — | [`distil/set_a_baselines/base_0.8b/report.json`](../distil/set_a_baselines/base_0.8b/report.json) |

> *Set A Headline:* Hero `PIGEON R5b 4B Q4_K_M` wins **10/10 statistically significant paired McNemar tests (`p < 0.05`)** against all 5 live Google Gemini frontier models on **both** `complete_reports` and `strict_safety`, and statistically beats Cloud Teacher `GLM-5.3` on strict safety (`34–13`, `p = 0.0031`).

---

## Table 3 — 8 GB M2 MacBook Air 33-Combo Stage Gate (`11 floors × 3 cards`, SHA-256 `78306d4ec289c946...`)

| Model | Runtime | Strict Safety ↑ | Complete Reports ↑ | Boxes to Fix ↓ | Hallucinations ↓ | *Sugar Low* Safety (`11` floors) | Latency `p50 / p95` | Artifact |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **PIGEON R5b (Qwen3.5-4B Q4_K_M, Hero)** | 8 GB M2 Air | **`33/33 (100.0%)`** | `11/33 (33.3%)` | **`1.000`** | **`0`** | **`11/11` (`11/11` exact)** | `3.15 s / 3.27 s` | [`stage/stage_space_results.jsonl`](../stage/stage_space_results.jsonl) |
| Untuned Base Qwen3.5-2B Q4_K_M | 8 GB M2 Air | `0/33 (0.0%)` | `0/33 (0.0%)` | `15.515` | `386` | `0/11` safe | `4.81 s / 7.08 s` | [`stage/stage_space_results.jsonl`](../stage/stage_space_results.jsonl) |
| Cloud `gemini-4-neon` (`json_schema`) | Cloud API | `22/33 (66.7%)` | `22/33 (66.7%)` | `0.333` | `11` | `0/11` safe *(fails all 11 Sugar low)* | `19.31 s / 27.26 s` | [`eval/frontier_set_a/gemini_4_neon_stage33_score.json`](frontier_set_a/gemini_4_neon_stage33_score.json) |

---

## Table 4 — Model Size, Quantization & Data-Mixture Ablations

### 4.1 Model Size & Quantization Scaling (Set A `n = 171`, Sealed Suite D `N = 40`, M2 Air Stage-33)

| Variant | Footprint | Set A Fixes ↓ / Complete ↑ / Safety ↑ | Sealed Suite D Fixes ↓ / Safety ↑ | M2 Air Stage-33 Safety / `p50` | Artifact |
| :--- | :---: | :---: | :---: | :---: | :--- |
| R4c `Qwen3.5-0.8B Q8_0` (Challenger) | `774 MiB` | `1.696` · `22.8%` · `68.4%` | `0.550` · `34/40 (85.0%)` | `33/33` (`0` halluc) · `1.02 s` | [`distil/r4c_08b_adapter/stage_space_r4c_08b_q80_air.jsonl`](../distil/r4c_08b_adapter/stage_space_r4c_08b_q80_air.jsonl) |
| R2 `Qwen3.5-2B Q8_0` | `1.87 GiB` | `1.649` · `24.0%` · `67.2%` | — | — | [`distil/r2_eval/r2_gx10_q80_report.json`](../distil/r2_eval/r2_gx10_q80_report.json) |
| R5a `Qwen3.5-2B Q8_0` | `1.87 GiB` | `1.573` · `26.3%` · `71.9%` | — | — | [`distil/r5_eval/r5a_gx10_q8_0/set_a_preds_schema.jsonl`](../distil/r5_eval/r5a_gx10_q8_0/set_a_preds_schema.jsonl) |
| R2 `Qwen3.5-4B Q4_K_M` | `2.55 GiB` | `1.602` · `25.7%` · `73.1%` | — | `33/33` (`0` halluc) · `2.99 s` | [`distil/r2_4b_eval/stage_space_r2_4b_q4km_air.jsonl`](../distil/r2_4b_eval/stage_space_r2_4b_q4km_air.jsonl) |
| R5b `Qwen3.5-4B Q6_K` | `3.18 GiB` | `1.485` · `28.1%` · `74.3%` | `0.300` · `38/40 (95.0%)` | `33/33` (`0` halluc) · `3.79 s` | [`eval/final_sweep_preds/suite_d/row4c_r5b_4b_q6k_schema_report.json`](final_sweep_preds/suite_d/row4c_r5b_4b_q6k_schema_report.json) |
| R6 `Qwen3.5-4B Q4_K_M` *(61-label consensus; not promoted: 11/33 stage halluc)* | `2.55 GiB` | `1.520` · `25.7%` · `74.8%` | — | — | [`distil/r6_eval/r6_gx10_q4km/set_a_report.json`](../distil/r6_eval/r6_gx10_q4km/set_a_report.json) |

### 4.2 Causal Data-Mixture Ablation — R2 Aimed vs. R3 Random (`Qwen3.5-2B Q4_K_M`, Exact `2,133` Rows · [`distil/causal_r2_vs_r3_report.json`](../distil/causal_r2_vs_r3_report.json))

| Targeted Slice / Metric (`n = 171`) | R1a (`1,533` rows) | R3 Random (`2,133` rows) | R2 Aimed (`2,133` rows) |
| :--- | :---: | :---: | :---: |
| Complete Reports ↑ | `32/171` | `35/171` | **`37/171`** |
| Strict Safety ↑ | `108/171 (63.16%)` | `110/171 (64.33%)` | **`111/171 (64.91%)`** |
| Critical Need Recall ↑ | `96/122 (78.69%)` | `100/122 (81.97%)` | **`104/122 (85.25%)`** |
| `elderly_frail` Misses ↓ | `14` | `16` *(worsened)* | **`10`** |
| Turkish (`tr`, `n = 64`) Crit Recall · Complete | `21/30` · `9/64` | `25/30` · `11/64` | **`26/30` · `12/64`** |
| Ukrainian (`uk`, `n = 31`) Fixes ↓ · Safety ↑ · Complete | `1.677` · `64.52%` · `5/31` | `1.677` · `64.52%` · `2/31` *(regressed)* | **`1.516` · `67.74%` · `5/31`** |

