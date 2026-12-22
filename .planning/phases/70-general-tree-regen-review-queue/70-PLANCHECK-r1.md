# Phase 70 PLANCHECK-r1（agy，2026-12-14）

**結論：PASS**（阻斷項 0 項；討論項 3 項）

## 範圍變更核對（唯讀）
1. **(a) 既有測試「直寫 live」假設是否已在 T8 列全**：
   - `tests/test_batch_tree_rebuild.py`（共 8 個測試）中，`test_physician_notes_preserved_across_rebuild`（`:68`）、`test_snapshot_creation_and_directory_validation`（`:247`）、`test_auto_restore_on_physician_notes_mismatch`（`:285`）皆呼叫 `rebuild_tree()` 並假設直接寫入 live／建立快照；`test_real_llm_batch.py::test_real_llm_tree_rebuild`（`:182`）亦假設寫入 live。
   - T8 已明確納入 `test_batch_tree_rebuild.py` 與 `test_real_llm_batch.py::test_real_llm_tree_rebuild`，涵蓋完整 ✔。
2. **(b) 行為變更（診所樹不再自動生效）是否明確說明**：
   - 第 2 節（`:28`）與第 6 節（`:78`）已明確說明「診所樹不再自動生效，必須醫師核准才生效，且會增加審核量」✔。
3. **PASS 條件**：計畫可測（T1–T4 測試先行、T8 更新既有測試、T9 副本驗證與雜湊比對）、T1–T9 每個任務皆有驗收、不在未經確認下改寫正式 `clinic.db` 或 `prod.sha256` ✔。

## 阻斷項
- 0 項。

## 討論項（非阻斷）
- **D1（第 7 節決策 2：UI 範圍）**：目前預設僅實作 CLI（`scripts/review_tree_regen.py`），不提供網頁 UI，執行前需使用者確認無異議。
- **D2（第 7 節決策 3：正式 `clinic.db` 遷移時機與備份）**：`scripts/migrate_tree_regen_proposals.py` 須經使用者明確確認並先備份後，始得對正式 `clinic.db` 執行；本階段僅在測試副本驗證。
- **D3（T9 GPU 負載與結案告知）**：執行 `test_real_llm_tree_rebuild` 前須經使用者同意 GPU 負載；結案時須依第 2 節提醒使用者診所樹審核量將增加。
