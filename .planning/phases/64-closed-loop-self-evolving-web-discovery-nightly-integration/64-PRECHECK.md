# Phase 64 Precheck (`64-PRECHECK.md`)

日期：2026-12-04  
預檢者：agy（Executor Prechecker）  
工作目錄：`/home/hsuyungfeng/DevSoft/clinicbrain`

## 1. 環境與工具實測

| 項目 | 指令 | 結果 |
|---|---|---|
| `.venv` 與 `pytest` | `.venv/bin/python -m pytest --version` | `pytest 9.2.0`（exit 0） |
| `run_web_research_batch.py` | `.venv/bin/python scripts/run_web_research_batch.py --help` | 正常輸出 CLI 說明（exit 0） |
| `run_nightly_batch.py` | `.venv/bin/python scripts/run_nightly_batch.py --help` | 正常輸出 CLI 說明（exit 0） |

## 2. Port 衝突檢查（對照 `notes/local-ports.md`）

- Phase 64 僅新增/修改離線批次腳本與既有 FastAPI 管理路由（`src/api/routes/admin/trees.py`，port `8000`），**未新增任何監聽 Port**，與 `notes/local-ports.md` 無衝突。

## 3. 資料庫 Schema 唯讀檢查（`file:clinic.db?mode=ro`）

- 現有資料表數量：49
- `web_discovery_queue`：`False`（無命名衝突，可安全以 `CREATE TABLE IF NOT EXISTS` 建立）
- `source_signals`：`False`（無命名衝突）
- `video_render_queue`：`False`（無命名衝突）
- `web_research_cache` / `faq_cache` / `page_index_trees`：`True`（皆存在）
- 正式 `clinic.db` 未進行任何寫入。

## 4. 既有檔案路徑檢查

以下計畫涉及之既有檔案全數存在（10/10）：
- `scripts/run_web_research_batch.py`
- `src/batch/runner.py`
- `src/batch/patient_prefill_plan.py`
- `scripts/run_nightly_batch.py`
- `src/batch/patient_prefill.py`
- `src/batch/faq_generator.py`
- `src/pageindex/prompt_template.py`
- `src/api/routes/admin/trees.py`
- `src/refresh/applier.py`
- `src/utils/price_mask.py`

## 回報

已寫入 `64-PRECHECK.md` 並將回報 Claude（pane `wB:p1`）。
