# Phase 65 Precheck (`65-PRECHECK.md`)

日期：2026-12-04  
執行者：agy（Plan Checker）  
模式：唯讀預檢（未寫入正式 `clinic.db`）

## 1. `.venv` pytest 可執行性

- 執行指令：`cd clinicbrain && .venv/bin/pytest -q --tb=short`
- 結果：`.venv/bin/pytest`（pytest 9.2.0）可正常啟動與執行測試（已確認進入測試執行，於 3% 處觀察到部分既有測試失敗 `F` 後中止，未影響本預檢之可執行性判定）。

## 2. `upsert_faqs` 呼叫點盤點

- 搜尋指令：`grep -rn --exclude-dir=__pycache__ "upsert_faqs(" src scripts tests`
- 總匹配數：**132 處**（含註解、docstring 與測試）。
- `src/` 與 `scripts/` 主要實質呼叫點：
  - `src/soap/distiller.py:195`
  - `src/refresh/applier.py:73`
  - `src/api/routes/admin/upload.py:248, 596`
  - `src/api/routes/sync.py:409`
  - `src/scraper/drafts.py:191`
  - `src/scraper/distill_pipeline.py:278`
  - `src/pageindex/general_fallback.py:122`
  - `src/batch/gap_checker.py:567`
  - `src/batch/patient_prefill.py:399`
  - `src/batch/faq_generator.py:410`
  - `src/visual/icd10_catalog.py:225`
  - `scripts/rebuild_facelift_and_cervicoplasty.py:313`
  - `scripts/run_stage1_ingestion.py:263`
  - `scripts/distill_vendome_trees_and_faqs.py:1474`
- **相容性結論**：絕大多數呼叫端皆使用 `inserted, updated, unchanged = upsert_faqs(...)` 3-tuple unpacking，`upsert_faqs` 預設回傳值必須維持 3-tuple。

## 3. `clinic_schema.sql` 與 `clinic.db`（唯讀 `mode=ro`）檢查

- `src/db/clinic_schema.sql`：
  - `web_research_cache`：**無**（`clinic_schema.sql` 尚未定義此表）。
  - `faq_provenance`：**無**（未與既有表衝突）。
- `clinic.db`（以 `file:clinic.db?mode=ro` 唯讀開啟）：
  - `web_research_cache`：**存在**，目前欄位為 `['url', 'clinic_name', 'content_sha256', 'last_crawled_at', 'status', 'faq_inserted', 'trees_written']`（尚無 `errors` 欄位）。
  - `faq_provenance`：**不存在**（無衝突）。

## 4. 計畫檔案路徑存在性

- `src/scraper/distill_pipeline.py`：存在
- `scripts/run_web_research_batch.py`：存在
- `src/db/clinic_schema.sql`：存在
- `src/pageindex/faq_writer.py`：存在

## 回報

已寫入 `65-PRECHECK.md` 並將回報 Claude（pane `wB:p1`）。
