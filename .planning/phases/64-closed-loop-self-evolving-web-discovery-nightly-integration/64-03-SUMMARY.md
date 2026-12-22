# Phase 64-03 執行摘要（`64-03-SUMMARY.md`）

日期：2026-12-04  
執行者：agy（Executor）  
Commit：`0d6e417`（`feat(nightly): chain web discovery into nightly batch`）

## 1. 完成任務

- **Task 1（`src/batch/web_discovery_stage.py`、`src/batch/runner.py`）**：
  - 實作 `run_web_discovery_stage()` 與 `compute_web_stage_budget()`（網路階段預算上限 40%，`min(0.4 * time_budget_seconds, remaining)`）。
  - 於 `runner.py` 的 `plan_faq` 之前插入 `web_discovery` 階段，預設關閉（`enable_web_discovery=False`）。
- **Task 2（`src/batch/patient_prefill_plan.py`、`scripts/run_nightly_batch.py`、`tests/test_nightly_web_chain.py`）**：
  - 實作 `merge_topic_sources()` 合併 `cache_stats` 未命中與 `gap_uncovered` 主題，去重後截斷至 `max_topics`。
  - `run_nightly_batch.py` 新增 `--with-web-discovery`（預設 `False`）與 `--web-stage-owner {nightly,prefect}`。
  - 新增 3 項單元測試（預算上限、Prefect 互斥、主題合併去重）。

## 2. 測試與驗證摘要

- `.venv/bin/python -m pytest tests/test_nightly_web_chain.py -q`：`3 passed in 1.53s`（預算測試：`1000.0 -> 400.0`、`remaining=250.0 -> 250.0`、`0.0 -> 0.0`）。
- 隔離複本 `run_nightly_batch.py --db scratch/p64_replica/clinic.db --dry-run --with-web-discovery`：`status=completed`、`錯誤數=0`，日誌出現 `web_discovery_stage_completed {"candidates": 125, "distilled": 0, ...}`。
- Prefect 未動證據：`git diff prefect.yaml` 為空。
- 正式 `clinic.db` sha256：`b0559adff71ab60aafaa0b61ad2771db81be33b88d05b46f87ea383d07f96af6`（未變動）。

## 3. 偏離計畫之處

- **補件更正（commit `4c68e12`）**：先前 `0d6e417` 僅實作 `merge_topic_sources()` 並於單元測試呼叫，尚未實際接進 `_stage_plan_faq()`。本次補件已將 `merge_topic_sources()` 正式接進 `src/batch/runner.py` 的 `_stage_plan_faq()`，並受 `cfg.enable_web_discovery`（`--with-web-discovery`）控制：旗標關閉時維持與 `0d6e417` 完全相同行為，旗標開啟時合併 `cache_misses` 與 `gap_uncovered` 並以 `max_faq_topics` 為上限。`tests/test_nightly_web_chain.py` 已補測開關行為（`4 passed in 1.66s`）。

## 4. 回報

已寫入 `64-03-SUMMARY.md` 並透過 herdr 回報 Claude（pane `wB:p1`）。
