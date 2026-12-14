# Phase 70 PLANCHECK（agy，2026-12-14）

**結論：PASS**（阻斷項 0 項；討論項 3 項）

## 現況核對（唯讀）
- `src/batch/tree_rebuild.py:150-156`：`if not existing_clinic_id:` 直接回傳 `TreeRebuildResult(..., status="skipped", reason="no_clinic_id")`，不呼叫 LLM ✔。
- `src/batch/runner.py:522-538`：`_stage_rebuild_trees` 僅處理 `rebuilt` / `unchanged` / `rejected` / `error`，未處理 `rebuild_res.status == "skipped"`，故不會遞增 `summary.trees_skipped`（`:511` 僅於 `not proc_name` 時遞增）✔。
- `src/batch/tree_rebuild.py:103`：`WHERE needs_regeneration = 1` ✔。
- `clinic.db`（`mode=ro` 實測）：`page_index_trees.review_status` 為 `approved: 89`、`rejected: 3`；`needs_regeneration = 1` 為 `0` 筆 ✔。
- `tests/test_real_llm_batch.py:197`：目前確有 `no_clinic_id` 略過之既有假設（實作 T6 後該測試需同步對齊新行為）。

## PASS 條件核對
- 計畫可測：T1–T4 測試先行，T8 於測試副本執行並比對 `clinic.db` 前後雜湊 ✔。
- 每個任務有驗收：T1–T8 皆有明確驗收標準 ✔。
- 不改動診所樹流程：第 2 節「非目標」與第 5 節 `test_batch_tree_rebuild.py` 不退化明確鎖定 ✔。
- 不在未經確認下改寫正式 `clinic.db` 或 `prod.sha256`：第 3.1 節、第 6 節、第 7.3 節明確鎖定 ✔。

## 阻斷項
- 0 項。

## 討論項（非阻斷）
- **D1（第 7 節決策 1 & 2）**：診所樹是否改走審核佇列、是否需網頁 UI，計畫已明確排除於本階段之外，執行前需使用者確認無異議。
- **D2（第 7 節決策 3：正式 `clinic.db` 遷移時機與備份）**：`scripts/migrate_tree_regen_proposals.py` 須經使用者明確確認並先備份後，始得對正式 `clinic.db` 執行；本階段測試僅在隔離副本進行。
- **D3（`test_real_llm_batch.py:197` 與 GPU 負載）**：T6 改動通用樹分支後，`test_real_llm_tree_rebuild` 原「通用庫被 `no_clinic_id` 略過」的斷言需同步更新為「產生 `pending` 候選且 live 不變」；且 T8 跑真實 LLM 測試前需經使用者同意 GPU 負載。
