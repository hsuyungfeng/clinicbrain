# Phase 64-02 執行摘要（`64-02-SUMMARY.md`）

日期：2026-12-04  
執行者：agy（Executor）  
Commit：`e66538a`（`feat(signals): add source signal scoring and epsilon slice`）

## 1. 完成任務

- **Task 1（`src/scraper/source_signals.py`、`tests/test_source_signals.py`）**：
  - 實作 `label_from_faq_row()`、`classify_page_type()`（共用療程關鍵字）、`beta_score()`（Beta 平滑與樣本數 < 5 先驗回退）、`rank_queue()` 與 `epsilon_slice()`（ε=0.2 探索，未嘗試過者優先輪轉）。
  - 新增 3 項單元測試。
- **Task 2（`scripts/build_source_signals.py`、`scripts/run_web_research_batch.py`、`src/db/clinic_schema.sql`）**：
  - `build_source_signals.py` 以 `mode=ro` 讀取 `faq_cache`，重建 `source_signals` 表並輸出 `logs/funnel/source_signals_<date>.json`。
  - `run_web_research_batch.py` 的 `select_daily_slice()` 改用 `epsilon_slice()`。
  - 依 D1 同步將 `source_signals` 表定義寫入 `src/db/clinic_schema.sql`。

## 2. 測試與驗證摘要

- `.venv/bin/python -m pytest tests/test_source_signals.py -q`：`3 passed in 1.42s`。
- **對帳（隔離複本 `scratch/p64_replica/clinic.db`）**：
  - `build_source_signals.py`：`total_approved = 766`、`total_rejected = 143`、`total_reviewed = 909`（與 `faq_cache` `source_type='web_upload'` 審核筆數 766+143=909 完全一致）。
- **額外驗收（連續兩次切片不重疊）**：
  - 於隔離複本寫入 60 筆候選後，連續執行兩次 `--dry-run --daily-slice 25`（第一次後標記 `last_attempted_at`）：`slice1 = 25`、`slice2 = 25`、`overlap = 0`。
- 正式 `clinic.db` sha256：`b0559adff71ab60aafaa0b61ad2771db81be33b88d05b46f87ea383d07f96af6`（未變動）。

## 3. 偏離計畫之處

- 依 `64-PLANCHECK.md` D1 討論項，同步將 `source_signals` 定義補入 `src/db/clinic_schema.sql`。
- 修正 `epsilon_slice()` 排序優先序為 `last_attempted_at ASC NULLS FIRST, priority DESC` 並優先從 `last_attempted_at IS NULL` 抽取探索樣本，確保連續兩次切片不重疊。

## 4. 回報

已寫入 `64-02-SUMMARY.md` 並透過 herdr 回報 Claude（pane `wB:p1`）。
