# Phase 65-01 Summary (`65-01-SUMMARY.md`)

日期：2026-12-04  
執行者：agy（Executor）  
計畫：`65-01-PLAN.md`（含 `65-PLANCHECK.md` D1 補記）

## 變更檔案

- `src/scraper/distill_pipeline.py`：新增 `DistillationResult.tree_gate`（預設 `"not_run"`）與 `_classify_faq_llm_error()`，將 `faq_llm` 例外分類為 `faq_llm:timeout` / `faq_llm:connect` / `faq_llm:bad_response`；`has_procedure=false` 時設定 `tree_gate="skipped_no_procedure"`，通過時設定 `tree_gate="passed"`。
- `src/db/clinic_schema.sql`：依 D1 補記新增 `CREATE TABLE IF NOT EXISTS web_research_cache`（含 `errors TEXT NOT NULL DEFAULT '[]'`），確保全新建庫與既有庫皆可執行。
- `scripts/run_web_research_batch.py`：`_ensure_cache_table()` 補齊 `PRAGMA table_info(web_research_cache)` 檢查與 `ALTER TABLE ADD COLUMN errors TEXT NOT NULL DEFAULT '[]'`；批次寫入 `json.dumps(res.errors)`；日誌新增 `tree_gate=%s, errors=%s`。
- `tests/test_tree_gate_visibility.py`：新增 7 項測試，涵蓋閘門兩條路徑、LLM 錯誤分類、既有表 ALTER 遷移與空白 DB `clinic_schema.sql` 建表。

## `must_haves` 逐條對照

| `must_haves` | 狀態 | 證據 |
|---|---|---|
| `has_procedure=false` 時，`result.errors` 含 `skipped_no_procedure`，且寫入 `web_research_cache.errors`（JSON 陣列） | PASS | `distill_pipeline.py` 設定 `result.tree_gate = "skipped_no_procedure"` 與 `result.errors.append("skipped_no_procedure")`；`run_web_research_batch.py` 寫入 `json.dumps(res.errors)`。 |
| `faq_llm` 錯誤區分 timeout / connect / bad_response | PASS | `_classify_faq_llm_error()` 實作並通過 `test_faq_llm_error_classification` 3 組參數化測試。 |
| 不放寬任何合規閘門 | PASS | 未更動 `has_procedure` 判定、`validate_composed`、`dosage_or_prescription` 與禁詞檢查。 |
| 批次日誌每頁輸出 `tree_gate=<reason>` 與錯誤清單 | PASS | `run_web_research_batch.py` `logger.info` 新增 `tree_gate=%s, errors=%s`。 |

## 測試與實測證據

### 修正前失敗輸出
```
FFFFFFF                                                                  [100%]
FAILED tests/test_tree_gate_visibility.py::test_tree_gate_skipped_no_procedure_sets_reason_and_stops_early - AttributeError: 'DistillationResult' object has no attribute 'tree_gate'
FAILED tests/test_tree_gate_visibility.py::test_tree_gate_has_procedure_true_attempts_tree - AttributeError: 'DistillationResult' object has no attribute 'tree_gate'
FAILED tests/test_tree_gate_visibility.py::test_faq_llm_error_classification[exc0-faq_llm:timeout]
FAILED tests/test_tree_gate_visibility.py::test_faq_llm_error_classification[exc1-faq_llm:connect]
FAILED tests/test_tree_gate_visibility.py::test_faq_llm_error_classification[exc2-faq_llm:bad_response]
FAILED tests/test_tree_gate_visibility.py::test_ensure_cache_table_adds_errors_column_on_existing_table
FAILED tests/test_tree_gate_visibility.py::test_clinic_schema_sql_creates_web_research_cache_with_errors
7 failed in 1.82s
```

### 修正後通過輸出
```
.venv/bin/python -m pytest tests/test_tree_gate_visibility.py -q
.......                                                                  [100%]
7 passed in 1.62s
```

### 副本 `scratch/p65_replica/clinic.db` 遷移驗證
```
replica cols: ['url', 'clinic_name', 'content_sha256', 'last_crawled_at', 'status', 'faq_inserted', 'trees_written', 'errors']
```

## 回報

已寫入 `65-01-SUMMARY.md` 並將回報 Claude（pane `wB:p1`）。
