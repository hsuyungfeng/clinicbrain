# Phase 66：正式庫建表審核與遷移計畫

狀態：**待核准，尚未執行任何寫入**。依 CLAUDE.md §1，正式庫寫入需使用者明確核准。

## 1. 唯讀盤點（2026-12-04，sha256 cec0b79a…）

| 物件 | 正式庫 | clinic_schema.sql | 備註 |
|---|---|---|---|
| faq_provenance | 不存在 | 有（L570） | Phase 65-03 |
| faq_cluster_link | 不存在 | 有（L579） | Phase 65-02，僅建議用途 |
| web_research_cache | 存在 | 有（L558） | **缺 `errors` 欄位** |
| web_discovery_queue | 不存在 | 有 | Phase 64-01，正式庫未建 |
| source_signals | 不存在 | 有 | Phase 64-02，正式庫未建 |
| video_render_queue | 不存在 | 有 | Phase 64-04，正式庫未建 |

風險：
- `web_research_cache.errors` 目前只會由 `run_web_research_batch.py` 的 `_ensure_cache_table()` 在執行時 ALTER 補上。若在正式庫直接跑批次，等於隱性遷移，且無人審核。
- Phase 64 的三張表在 schema 檔中已定義，但正式庫從未套用，代表 Phase 64 的「已完成」僅存在於副本與 schema 檔，正式環境未生效。
- 正式庫 `faq_cache` 1623 筆、`page_index_trees` 92 筆；所有遷移必須為純新增（CREATE TABLE IF NOT EXISTS / ADD COLUMN），不得改寫既有列。

## 2. 目標
審核後決定：哪些物件要進正式庫、以什麼順序、如何驗證與回復。**本階段只產出審核結論與遷移腳本草案，不寫正式庫。**

## 3. 任務

A. 審核 schema 差異：逐一比對 clinic_schema.sql 與正式庫的欄位、索引、觸發器，列出差異清單（唯讀）。
B. 遷移草案（僅寫檔，不執行）：`scripts/migrations/066_phase65_64_tables.sql`，全部使用 IF NOT EXISTS；`errors` 欄位以 PRAGMA 檢查後 ALTER。
C. 副本演練：以 backup API 複製正式庫到 `scratch/p66_rehearsal/clinic.db`，套用草案，驗證：
   - 列數不變（faq_cache 1623、page_index_trees 92）
   - integrity_check = ok
   - 新表可寫入與查詢
   - 既有測試基準比對（worktree 方法）新增失敗為零
D. 回復計畫：遷移前產生 `clinic.db.bak-066-<時間>`（sha256 記錄）；回復即以備份覆蓋，並記錄步驟。
E. 正式套用：**僅在使用者核准 C 的結果後**，由使用者明確指示執行；執行前再次核對 sha256 與備份。
F. 停用風險：在正式套用前，不得以 `--allow-prod-db` 執行任何批次，避免隱性遷移。

## 4. 驗收
- 差異清單完整，每項有唯讀查詢證據。
- 副本演練通過 C 的四項檢查。
- 草案 SQL 可重複執行（idempotent）。
- 回復步驟在副本上實際演練過一次。

## 5. 需要使用者決定
1. 是否要把 Phase 64 的三張表（web_discovery_queue、source_signals、video_render_queue）一併進正式庫，還是只進 Phase 65 的兩張表？
2. `faq_cluster_link` 在正式庫的用途：僅供審核參考（Plan 02 已定位為建議），是否同意建表？
3. 正式套用的時點。

## 6. 使用者決定（2026-12-04）
1. Phase 64 三張表（web_discovery_queue、source_signals、video_render_queue）一併進正式庫。
2. 同意在正式庫建 faq_cluster_link。
3. 「動畫可以自動生成」：意義未明，待確認，未納入本次遷移。

## 7. 副本演練結果（scratch/p66_rehearsal/clinic.db）
- 草案：scripts/migrations/066_phase64_65_tables.sql（5 張表）＋ web_research_cache.errors（PRAGMA 檢查後 ALTER）。
- 列數前後：faq_cache 1623→1623、page_index_trees 92→92、web_research_cache 24→24。
- integrity_check = ok；5 張新表存在；新表寫入與刪除成功。
- 正式庫 sha256 演練前後皆為 cec0b79a…（未寫入）。

## 8. 待確認事項
- faq_cluster_link 在 schema 檔為 (cluster_id, faq_id) 結構，與 Plan 02 規格的成對結構（faq_id_a/b）不一致，需決定以哪一版為準再建表。
- 正式套用前需先備份並記錄 sha256，套用須使用者明確指示。
