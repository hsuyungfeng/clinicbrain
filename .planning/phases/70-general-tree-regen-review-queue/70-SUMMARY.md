# Phase 70 執行摘要（SUMMARY）

日期：2026-12-14　依據：70-PLAN.md r2（PLANCHECK-r2 PASS）　狀態：**完成**（T1–T11 完成；GPU 測試、UI 實測、正式庫遷移皆已依使用者同意執行，結果見 §4）

## 1. 完成項目

| 任務 | 內容 | 位置 | 結果 |
|---|---|---|---|
| T1–T4 | 候選佇列行為測試（夜間只產生候選、核准/駁回、stale 拒絕、REVIEW_PHYSICIAN 必填） | `tests/test_tree_regen_queue.py` | 9 passed |
| T5 | 候選表建立（冪等）；夜間程式不自行建表 | `src/batch/tree_regen_queue.py`、`scripts/migrate_tree_regen_proposals.py` | 冪等測試通過；遷移腳本預設 dry-run，`--confirm` 才執行，執行前先備份 |
| T6 | 夜間改走候選；新增計數 `trees_proposed` / `trees_already_pending`；缺表時整段略過並記錯誤 | `src/batch/runner.py` | runner 測試通過 |
| T7 | 審核 CLI：list / show / approve / reject | `scripts/review_tree_regen.py` | 4 passed |
| T8 | 更新既有樹測試至候選/核准語意（6 個原本失敗，見 §3） | `tests/test_batch_tree_rebuild.py`、`tests/test_batch_runner.py`、`tests/test_real_llm_batch.py::test_real_llm_tree_rebuild`（僅改程式，未執行） | 6 passed（樹測試）；real-LLM 測試僅收集 |
| T10 | 網頁 API：列表、明細差異、核准（stale → 409）、駁回（缺 reason → 422 且不寫入） | `src/api/routes/admin/tree_regen.py`、已掛載於 `admin/__init__.py` | 6 passed |
| T10 UI | 管理介面新增「🧬 推理樹重建候選」分頁：差異檢視、兩段式核准確認、駁回必填原因 | `src/web/static/index.html`、`src/web/static/app.js` | 瀏覽器實測通過（T11，見 §4） |

核准與駁回的寫入邏輯只實作一次（`approve_tree_proposal` / `reject_tree_proposal`），CLI 與 API 共用。

## 2. 行為變更（需在結案時對外說明）

- **診所樹不再自動生效**：夜間重建產生的新內容改為候選，醫師核准後才覆寫線上內容與 `content_version`。
- **線上內容保持不變直到核准**：舊的 `rebuild_tree` 會把 `review_status` 退回 `pending` 而隱藏內容；新流程下，已核准的線上內容維持可見，直到候選被核准。
- **手寫樹不再於夜間被覆寫**：`tree_overwrote_handwritten` 的覆寫發生在核准時。
- **核准時註記保護**：寫入後若 `*_physician_notes` 有變動，整筆交易回滾（不再是寫入後還原）。

## 3. 測試結果（副本，非 GPU）

- 本次新增/修改的相關組合：**74 passed、9 failed**。
- 9 個失敗分類：
  - `test_review_faq_cli.py` 4 個：**既有失敗**（前次紀錄即有，與本次無關）。
  - `test_admin_batch_and_ai.py` 2 個、`test_batch_distill_clinic_trees.py` 3 個：**既有失敗**，已於 HEAD（`5bc90ff`）乾淨工作樹對照，同樣失敗。
- 原本失敗的 `test_batch_tree_rebuild.py` 6 個：本次改寫後通過。原因是舊測試以 `hifu-lifting`（`clinic_id` NULL）為對象，且假設夜間直接寫入，兩者皆與目前設計不符。

## 4. 完成的後續項目（使用者 2026-12-14 同意）

1. **GPU 測試（T9）**：`test_real_llm_tree_rebuild` 單獨執行通過（27.7 秒）。真實 LLM 產生候選、核准後版本遞增、醫師註記保留。測試在正式庫隔離副本上進行。
2. **UI 實測（T11）**：在副本上以 `127.0.0.1:8097` 啟動服務（測試後已停止），瀏覽器實測結果：
   - 差異檢視正確並列線上與候選內容。
   - 駁回原因少於 4 字時，前端擋下並顯示提示，候選維持待審。
   - 兩段式核准（先按「核准並生效」，再按「確認核准」）成功，候選變為 approved，線上版本遞增。
   - 合法原因駁回成功，候選變為 rejected，線上內容不變。
   - 實測中發現並修正：已核准的候選在差異檢視會誤標「已過期」。`stale` 現只對待審候選判定，並有回歸測試。
   - 截圖一次逾時（渲染程序暫時無回應），以 API 與資料庫確認駁回已寫入。
3. **正式庫遷移**：已備份 `clinic.db.bak-20261214-173555`（備份 SHA-256 `551d5cb9…`，`quick_check` 通過，列數 92）後執行 `--confirm`。新表 `tree_regen_proposals` 已建立，正式庫 `quick_check` 通過，`page_index_trees` 列數維持 92。
   - 注意：`clinic.db` 為 WAL 模式，遷移寫入在 `clinic.db-wal`，因此主檔雜湊仍為 `551d5cb9…`。這不代表未變更。
   - 備份是以檔案複製取得，未包含當時的 WAL。遷移前 WAL 已確認無未寫回內容（備份可讀且列數與遷移前一致），但若要更嚴格，應以 SQLite backup API 重做備份。
4. **舊的 `rebuild_tree` 已移除**：`src/batch/tree_rebuild.py` 僅保留 `find_marked_trees`、`classify_tree_error` 與常數。移除後相關測試全數通過。

## 4.1 仍需注意

- `prod.sha256` 基準檔未更動，與正式庫雜湊不符為既有狀態，需由授權人員重簽。
- 既有失敗（與本次無關）：`test_review_faq_cli.py` 4 個、`test_admin_batch_and_ai.py` 2 個、`test_batch_distill_clinic_trees.py` 3 個（已於 HEAD 對照）。

## 5. 驗證紀錄

- 正式庫：`sha256` 前綴 `551d5cb9765f3fcf`，與開始前一致；`tree_regen_proposals` 不存在。
- 所有寫入測試均在 `isolated_db_path` / `isolated_conn` 副本上進行。
- 未推送、未開 PR、未提交（待你確認後再提交）。

## 6. 回報

- 本摘要由執行方（Claude）撰寫，**UAT 由 Claude 依本摘要與重跑測試核對，非 agy 自行驗收**。
- 收尾回報：尚待 agy 依 herdr-team 收尾規則回報（如派工中含此項）。
