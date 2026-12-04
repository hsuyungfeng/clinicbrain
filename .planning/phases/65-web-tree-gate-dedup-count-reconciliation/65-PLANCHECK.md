# Phase 65 Plan Check (`65-PLANCHECK.md`)

日期：2026-12-04  
審查者：agy（Plan Checker）  
審查範圍：`65-RESEARCH.md`、`65-01-PLAN.md` ～ `65-04-PLAN.md`、`clinicbrain/AGENTS.md`

## 結論

**PASS**

## 阻斷項（Blockers）

無（0 項）。

## 討論項（Discussion Items）

- **D1（`clinic_schema.sql` 的 `web_research_cache` 定義）**：`65-01-PLAN.md` 指定在 `src/db/clinic_schema.sql` 為 `web_research_cache` 新增 `errors TEXT` 欄位（ALTER 相容遷移），但實測 `clinic_schema.sql` 目前**尚未包含** `web_research_cache` 的 `CREATE TABLE` 定義（僅存在於 `clinic.db`）。若直接在 `clinic_schema.sql` 寫 `ALTER TABLE`，全新建庫（`seed_database.py`）會因表不存在而失敗。執行時應先在 `clinic_schema.sql` 補齊 `CREATE TABLE IF NOT EXISTS web_research_cache (...)`（含 `errors TEXT`），並於執行期腳本（`run_web_research_batch.py`）對既有 DB 以 `PRAGMA table_info` 檢查後再執行 `ALTER TABLE ADD COLUMN errors TEXT`。
- **D2（`upsert_faqs` 回傳值相容性，Plan 02 Task 2）**：經 grep 實測，`src/`、`scripts/`、`tests/` 共有 132 處 `upsert_faqs(` 匹配，絕大多數使用 `inserted, updated, unchanged = upsert_faqs(...)` 3-tuple unpacking。`65-02-PLAN.md` 雖要求「不改變既有回傳 tuple 的前三個欄位語意」，但若直接將預設回傳改為 4-tuple 或 dict，將破壞既有呼叫端。**必須**維持預設回傳 3-tuple，改以可選參數（如 `return_stats=False`）或獨立統計物件回傳 `dedup_skipped`。
- **D3（去重反例覆蓋）**：`65-02-PLAN.md` 已包含「洗牙後牙齒變敏感正常嗎？」vs「洗牙後出血腫脹多久會好？」反例，建議將 `65-RESEARCH.md` 提及的「洗牙後」vs「洗牙原理」一併納入 `tests/test_faq_semantic_dedup.py`，並依 36 筆真實樣本校準 `0.8` 門檻。

## 合規與可行性檢核

| 檢核項目 | 結果 | 說明 |
|---|---|---|
| 單一寫入路徑（`upsert_faqs` / `upsert_trees`） | PASS | Plan 02、03 均透過 `faq_writer.upsert_faqs` 寫入，未繞過權威路徑。 |
| `clinic_id` 必填規範 | PASS | 沿用既有 `upsert_faqs` 契約（`category='special'` 缺 `clinic_id` 拋 `ValueError`）。 |
| FTS5 `tokenize='trigram'` | PASS | Phase 65 未新增或修改任何 FTS5 虛擬表。 |
| 正式庫寫入保護 | PASS | Plan 01～04 均明確禁止寫入正式 `clinic.db`，僅使用 `scratch/p65_replica/clinic.db` 副本。 |
| Plan 02 去重位置與誤併防範 | PASS | Plan 02 明確規定去重在合規檢查通過之後執行，並設有正反例測試與 36 筆樣本校準。 |
| Plan 02/03 `upsert_faqs` 相容性 | PASS（附 D2） | 需維持預設 3-tuple 回傳（詳見 D2）。 |
| 計畫檔案路徑存在性 | PASS | 既有檔案（4/4）全數存在；新增檔案路徑明確。 |
| 測試指令可執行性 | PASS | `.venv/bin/python -m pytest` 可執行。 |

## 回報

已寫入 `65-PLANCHECK.md` 並將回報 Claude（pane `wB:p1`）。
