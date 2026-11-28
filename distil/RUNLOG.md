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
| `2026-11-28T22:06:48Z` | **Set A Testgen (150 rows)** | `d38f01b9-f42a-45ea-83f7-f637a6cea35d` | `849843bc-e1ee-41d1-8cb9-584bd2c02bb9` | `distil/configs/config-testgen-150.yaml` | `$0.28` (`13,843` tok) | Launched (`generate_synthetic_data_test`, 150 rows, equal 5-lang distribution DE/EN/UK/TR/AR). |
| *(dry-run only)* | **Smoke Train (128 rows)** | *(pending Set A + Teacher freeze)* | `849843bc-e1ee-41d1-8cb9-584bd2c02bb9` | `distil/configs/config-smoke-128.yaml` | `$0.24` (`11,813` tok) | Priced via `--dry-run`; launch right after Set A audit & 2× Teacher eval prompt freeze. |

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
