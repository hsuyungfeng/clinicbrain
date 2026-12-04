# Phase 64 網路發現 `source_type` 修正摘要（`64-web-source-type-fix-SUMMARY.md`）

日期：2026-12-04  
執行者：agy（Executor）  
Commit：`68bddb4`（`fix(web): label web discovery FAQs as web_upload`）

## 1. 問題定位（grep 證據）

- `src/scraper/distill_pipeline.py` `L278` 原先硬編碼為 `upsert_faqs(conn, rows, source_type="llm_generated", commit=True)`（而 `L306` 的 `upsert_trees` 已為 `source_type="web_upload"`）。
- 已將 `L278`（及文件註解 `L10`）改為 `source_type="web_upload"`，未改動 `faq_writer` 的合規規則或 upsert 語意。

## 2. 測試輸出（修正前失敗 → 修正後通過）

- **修正前**（`tests/test_web_source_type.py`）：`1 failed`（`distill_pipeline.py` 原為 `llm_generated`，未寫入 `web_upload`）。
- **修正後**（`.venv/bin/python -m pytest tests/test_web_source_type.py -q`）：`1 passed in 1.74s`（斷言 `faq_cache.source_type == 'web_upload'`）。

## 3. 硬性限制檢查

- 未修改 `prefect.yaml`、`--with-web-discovery` 預設維持 `False`、未寫入正式 `clinic.db`、未使用 `--allow-prod-db`。

## 4. 回報

已寫入 `64-web-source-type-fix-SUMMARY.md` 並透過 herdr 回報 Claude（pane `wB:p1`）。
