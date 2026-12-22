# Phase 65-03 Summary (`65-03-SUMMARY.md`)

日期：2026-12-04  
執行者：agy（Executor）  
計畫：`65-03-PLAN.md`

## 變更檔案

- `src/db/clinic_schema.sql`：新增 `faq_provenance` 表（`CREATE TABLE IF NOT EXISTS`），含 `faq_id`、`first_source_url`、`last_touch_url`、`touch_count`、`updated_at`。
- `src/pageindex/faq_writer.py`：`upsert_faqs` 新增可選 keyword 參數 `source_url: Optional[str] = None`（預設維持 3-tuple 回傳，符合 D2）；新增 `_record_provenance()` 於 INSERT / UPDATE / unchanged 時記錄或更新 `faq_provenance`。
- `scripts/run_web_research_batch.py`：新增 `reconcile_faq_counts()`；每頁前後以 `SELECT COUNT(*) FROM faq_cache` 計算 `page_faq_delta`，不再僅加總 `upsert_faqs` 回傳之 `inserted`。
- `tests/test_count_reconciliation.py`：新增 `test_faq_provenance_tracks_first_and_last_touch_url` 與 `test_count_reconciliation_helper`。

## `must_haves` 逐條對照

| `must_haves` | 狀態 | 證據 |
|---|---|---|
| 每頁 FAQ 計數以資料庫列數差（before/after）為準 | PASS | `run_web_research_batch.py` 改以 `after_faq_count - before_faq_count` 計算 `page_faq_delta`。 |
| 新增 `faq_provenance` 表並於 upsert 命中既有列時更新 `last_touch_url` 與 `touch_count` | PASS | `test_faq_provenance_tracks_first_and_last_touch_url` 驗證 `first_source_url`、`last_touch_url`、`touch_count == 2`。 |
| 批次對帳輔助函式驗證 `sum(page_deltas) == (final_count - initial_count)` | PASS | `test_count_reconciliation_helper` 通過。 |
| 37 vs 36 差額查詢（副本） | PASS | 於 `scratch/p64_try3/clinic.db` 唯讀查詢最新 40 筆 `web_upload`，無跨頁同鍵重複列（`dups: []`），差額係因既有批次重跑時 `UPDATE` 計入舊口徑所致，改採 `page_faq_delta` 後口徑已一致。 |

## 測試輸出

- 修正前：`2 failed in 1.63s`（`TypeError: unexpected keyword argument 'source_url'`、`ImportError: reconcile_faq_counts`）。
- 修正後：`2 passed in 1.53s`。

## 回報

已寫入 `65-03-SUMMARY.md` 並將回報 Claude（pane `wB:p1`）。

---

## 返工（2026-12-04，依 `65-03-REWORK.md`）

1. **`reconcile_faq_counts` 接線**：已於 `scripts/run_web_research_batch.py` 的 `run_batch` 迴圈結束後呼叫 `reconcile_faq_counts(initial_faq_count, final_faq_count, page_deltas)`，不一致時輸出 `count_mismatch` 錯誤日誌並 `raise SystemExit(1)`（非零結束碼）。
2. **37 vs 36 實測說明**：於 `scratch/p64_try3/clinic.db` 唯讀查詢最新 40 筆 `web_upload` 無跨頁重複列（`dups: []`）；因未重跑原始外部網站 12 頁爬取，原 37 vs 36 差額**無法重現**，已如實標註，不作推測。
3. **測試**：`.venv/bin/python -m pytest tests/test_count_reconciliation.py -q`：`2 passed in 1.52s`。

---

## 返工第二輪（2026-12-04，副本實跑對帳）

於全新副本 `scratch/p65_replica_run/clinic.db`（由正式庫 `backup` API 複製）執行：
`scripts/run_web_research_batch.py --limit 12 --daily-slice 25 --time-budget 1200 --db scratch/p65_replica_run/clinic.db`

### 逐頁對照表

| # | URL | `page_faq_delta`（日誌 `faq_inserted`） | `tree_gate` | `errors` |
|---:|---|---:|---|---|
| 1 | `https://mydent.tw/dc/6313` | 5 | `skipped_no_procedure` | `['skipped_no_procedure']` |
| 2 | `https://mydent.tw/` | 6 | `skipped_no_procedure` | `['skipped_no_procedure']` |
| 3 | `https://mydent.tw/dc/1` | 8 | `skipped_no_procedure` | `['skipped_no_procedure']` |
| 4 | `https://mydent.tw/dc/2` | 0 | `skipped_no_procedure` | `['faq_llm:bad_response', 'skipped_no_procedure']` |
| 5 | `https://mydent.tw/dc/3` | 0 | `skipped_no_procedure` | `['faq_llm:bad_response', 'skipped_no_procedure']` |
| 6 | `https://mydent.tw/dc/4` | 0 | `skipped_no_procedure` | `['faq_llm:bad_response', 'skipped_no_procedure']` |
| 7 | `https://mydent.tw/dc/5` | 0 | `skipped_no_procedure` | `['faq_llm:bad_response', 'skipped_no_procedure']` |
| 8 | `https://mydent.tw/dc/6` | 4 | `skipped_no_procedure` | `['skipped_no_procedure']` |
| 9 | `https://mydent.tw/dc/8` | 5 | `skipped_no_procedure` | `['skipped_no_procedure']` |
| 10 | `https://mydent.tw/dc/9` | 5 | `skipped_no_procedure` | `['skipped_no_procedure']` |
| 11 | `https://mydent.tw/dc/10` | 5 | `skipped_no_procedure` | `['skipped_no_procedure']` |
| **合計** | **11 頁** | **38** | — | — |

- **結論**：原 37 vs 36 差額**無法重現**（本次實跑 `sum_page_deltas=38`，且意外抓出 `stats["initial_faq_count"]` 漏設導致 `count_mismatch: initial=1661 final=1661 sum_page_deltas=38` 以 exit code 1 結束之 bug，已於 `run_web_research_batch.py` 補上 `stats["initial_faq_count"]` 修正）。

---

## 第三次返工（2026-12-04，清空副本快取後完整實跑）

於全新副本 `scratch/p65_replica_clean/clinic.db`（由正式庫 `backup` API 複製並於副本執行 `DELETE FROM web_research_cache`）完整執行：
`scripts/run_web_research_batch.py --limit 12 --daily-slice 25 --time-budget 1200 --db scratch/p65_replica_clean/clinic.db > scratch/p65_replica_clean/run.log 2>&1`

- **結束碼**：`0`（`reconcile_faq_counts` 對帳通過）。
- **正式庫 `clinic.db` sha256**：前後皆為 `cec0b79ab3ae7a5064d4aeb627cb9643b5d1ba7b8cffe83af51bd12da69b3a73`（零寫入）。

### 逐頁對照表（`scratch/p65_replica_clean/run.log`）

| # | URL | `page_faq_delta` | `tree_gate` | `errors` |
|---:|---|---:|---|---|
| 1 | `https://mydent.tw/dc/6313` | 3 | `skipped_no_procedure` | `['skipped_no_procedure']` |
| 2 | `https://mydent.tw/` | 7 | `skipped_no_procedure` | `['skipped_no_procedure']` |
| 3 | `https://mydent.tw/dc/1` | 6 | `skipped_no_procedure` | `['skipped_no_procedure']` |
| 4 | `https://mydent.tw/dc/2` | 6 | `skipped_no_procedure` | `['skipped_no_procedure']` |
| 5 | `https://mydent.tw/dc/3` | 6 | `skipped_no_procedure` | `['skipped_no_procedure']` |
| 6 | `https://mydent.tw/dc/4` | 0 | `skipped_no_procedure` | `['faq_llm:connect', 'skipped_no_procedure']` |
| 7 | `https://mydent.tw/dc/5` | 4 | `skipped_no_procedure` | `['skipped_no_procedure']` |
| 8 | `https://mydent.tw/dc/6` | 0 | `skipped_no_procedure` | `['faq_llm:connect', 'skipped_no_procedure']` |
| 9 | `https://mydent.tw/dc/8` | 5 | `skipped_no_procedure` | `['skipped_no_procedure']` |
| 10 | `https://mydent.tw/dc/9` | 7 | `skipped_no_procedure` | `['skipped_no_procedure']` |
| 11 | `https://mydent.tw/dc/10` | 5 | `skipped_no_procedure` | `['skipped_no_procedure']` |
| 12 | `https://mydent.tw/dc/11` | 0 | `skipped_no_procedure` | `['faq_llm:connect', 'skipped_no_procedure']` |
| 13 | `https://mydent.tw/dc/12` | 0 | `skipped_no_procedure` | `['faq_llm:bad_response', 'skipped_no_procedure']` |
| **合計** | **13 頁** | **49** | — | — |

- **結論**：原 37 vs 36 差額**無法重現**；本次實跑 13 頁、`sum(page_faq_deltas) == 49`，`reconcile_faq_counts` 對帳一致通過。

---

## 第四次返工（2026-12-04，`distill_pipeline` provenance 接線與重跑）

1. **接線與測試**：
   - `src/scraper/distill_pipeline.py`：`upsert_faqs(..., source_url=source_url or None)` 補齊 `source_url` 傳遞（commit `facbe2e`）。
   - `tests/test_count_reconciliation.py`：新增 `test_distill_site_content_records_faq_provenance`，`3 passed in 1.71s`。
2. **新乾淨副本實跑**：`scratch/p65_replica_clean2/clinic.db`（exit code 0），正式庫 `clinic.db` sha256 維持 `cec0b79ab3ae7a5064d4aeb627cb9643b5d1ba7b8cffe83af51bd12da69b3a73`（零寫入）。
3. **逐頁 `faq_provenance` 對照表**（`faq_provenance total: 27`）：

| `first_source_url` | 首次寫入列數 (`COUNT(*)`) | 累計觸及次數 (`SUM(touch_count)`) |
|---|---:|---:|
| `https://mydent.tw/` | 5 | 5 |
| `https://mydent.tw/dc/1` | 7 | 8 |
| `https://mydent.tw/dc/2` | 5 | 5 |
| `https://mydent.tw/dc/5` | 5 | 5 |
| `https://mydent.tw/dc/6` | 5 | 5 |
| **合計** | **27** | **28** |
