# Phase 70：所有待重建推理樹改走醫師審核佇列（規劃稿 r2，執行中）

日期：2026-12-14　依賴：Phase 68（`REVIEW_PHYSICIAN`、審核紀錄模式）　狀態：規劃稿 r2（待 agy PLANCHECK-r2；後端部分已依 r1 PASS 進行，UI 部分待 r2 PASS）

## 修訂紀錄

- r0（2026-12-14）：範圍為通用庫（`clinic_id IS NULL`）。agy PLANCHECK-r0 結論 PASS（0 阻斷、D1–D3）。
- r1（2026-12-14）：使用者決定「診所樹也改走審核佇列」。agy PLANCHECK-r1 結論 PASS（0 阻斷、D1–D3）。
- r2（2026-12-14）：使用者決定第 7 節決策 2 → **要網頁 UI**（r1 預設為僅 CLI，已推翻）。新增第 3.4 節與任務 T10–T11。決策 3 → 正式 `clinic.db` 遷移前**必須先回報並取得使用者確認，且先備份**。**r2 的範圍變更需 agy 重新複核；r1 的 PASS 不涵蓋 UI。**

## 1. 現況（已核實）

- `rebuild_tree`（`src/batch/tree_rebuild.py:150-156`）對 `clinic_id` 為空的樹一律回傳 `skipped / no_clinic_id`，不呼叫 LLM。
- `runner._stage_rebuild_trees`（`src/batch/runner.py:522-538`）只處理 `rebuilt / unchanged / rejected / error`，沒有處理 `skipped`，因此摘要不計數。
- 選樹條件：`needs_regeneration = 1`（`tree_rebuild.py:103`）。
- 目前所有樹（通用與診所）的重建都會直接寫入 live（upsert、`content_version` 遞增、保留 `*_physician_notes`）。
- 正式 `clinic.db`：`page_index_trees.review_status` 為 approved 89 / rejected 3；`needs_regeneration = 1` 為 0 筆。「待重建旗標累積」目前是**潛在問題**，尚未實際發生。
- 樹目前沒有審核佇列：Phase 68 的審核紀錄與分批列出只覆蓋 FAQ。

## 2. 目標與非目標

**目標**：所有待重建的推理樹（通用庫與診所樹），夜間只產生候選稿，進入醫師審核佇列。候選稿**只有醫師核准後**才覆寫 live 內容並遞增 `content_version`；駁回則 live 內容不變。

**非目標**：
- 不改 FAQ 的審核流程。
- 網頁 UI 已納入範圍（r2，見第 3.4 節）；CLI 與 UI 共用同一套寫入邏輯。
- 不改 `rebuild_tree` 的內容生成邏輯（`generate_tree`、`to_upsert_row`、快照格式維持不變）。

**行為變更（需在結案時說明給使用者）**：診所樹目前每晚會直接更新 live，改版後會先進入佇列，必須醫師核准才生效。

## 3. 設計

1. **新表 `tree_regen_proposals`**
   - 欄位：`id`、`doc_id`、`base_content_version`（產生候選時的版本）、`proposed_json`（候選的文字欄位）、`status`（`pending` / `approved` / `rejected`）、`reviewer`、`reason`、`created_at`、`reviewed_at`。
   - 以獨立遷移腳本 `scripts/migrate_tree_regen_proposals.py` 建立（可重複執行，冪等）。
   - **對正式 `clinic.db` 執行前必須經使用者確認**（見第 7 節）。

2. **夜間階段（所有待重建的樹）**
   - 對 `needs_regeneration = 1` 的樹：呼叫 `generate_tree` 產生候選。
   - 若該樹已有 `pending` 候選：略過，回報 `already_pending`。
   - 候選與現行內容無差異：回報 `unchanged`，清除旗標。
   - 其餘：寫入 `pending` 候選，並將 `needs_regeneration` 清為 0，避免每晚重複生成。
   - **不寫入 `page_index_trees` 的文字欄位**。
   - `runner` 補上 `skipped` 與新狀態的計數，摘要不再誤導。
   - 每晚上限沿用 `max_trees`，控制 GPU 負載。

3. **審核 CLI：`scripts/review_tree_regen.py`**
   - `list [--status pending]`、`show <id>`（顯示現行與候選的差異欄位）。
   - `approve <id>`：必須設定 `REVIEW_PHYSICIAN`。流程：
     a. 檢查 `base_content_version` 等於目前版本。不一致則拒絕，標示 stale，不覆寫。
     b. 寫快照（沿用 `snapshot_dir`）。
     c. 以候選文字欄位更新 live，**保留 `*_physician_notes` 原值**，`content_version + 1`，`needs_regeneration = 0`。
     d. 候選標為 `approved`，記錄 reviewer 與 `reviewed_at`。
   - `reject <id> --reason <text>`：reason 至少 4 個字元；live 內容不變；候選標為 `rejected`。

4. **網頁審核 UI（r2 新增）**
   - 後端：`src/api/routes/admin/tree_regen.py`，掛在既有 admin 路由下，沿用 `faq_review.py` 的審核者與權限模式（`REVIEW_PHYSICIAN`，未設定則拒絕）。
     - `GET /api/v1/admin/review/trees/regen?status=pending`：分批列出候選（含現行與候選的差異欄位）。
     - `POST /api/v1/admin/review/trees/regen/{id}/approve`：與 CLI 相同的核准邏輯（含 stale 檢查）。
     - `POST /api/v1/admin/review/trees/regen/{id}/reject`：body 必須含 `reason`（至少 4 字），缺少即 422，不寫入任何資料。
   - 前端：在既有管理介面加入「推理樹待審」分頁；核准與駁回都需要確認步驟，駁回必填原因；差異以逐欄並列顯示。
   - 所有 UI 與 API 驗證只在測試副本上的服務進行；不得部署到正式運行中的 8002 服務。
   - 核准/駁回的寫入邏輯只在 `src/batch/tree_regen_queue.py` 實作一次，API 與 CLI 共用，不得分叉。

## 4. 任務（測試先行）

| # | 類型 | 內容 | 驗收 |
|---|---|---|---|
| T1 | test | 夜間對通用樹與診所樹：`page_index_trees` 文字欄位不變、產生 `pending` 候選、`needs_regeneration` 變 0 | 測試先失敗、實作後通過 |
| T2 | test | `approve`：live 更新、`content_version + 1`、physician_notes 不變；`reject`：live 不變 | 同上 |
| T3 | test | `approve` 遇 `base_content_version` 不符：拒絕、live 不變 | 同上 |
| T4 | test | 未設定 `REVIEW_PHYSICIAN` 時 `approve` 拒絕 | 同上 |
| T5 | impl | 遷移腳本（冪等） | T1–T4 所需結構存在 |
| T6 | impl | 夜間分支改為候選流程 + `runner` 計數修正 | T1 通過；`skipped` 與新狀態出現在摘要 |
| T7 | impl | 審核 CLI | T2–T4 通過 |
| T8 | test-update | 更新既有假設「直寫 live」的測試：`test_batch_tree_rebuild.py` 與 `test_real_llm_batch.py::test_real_llm_tree_rebuild`（原本為綁定診所代碼以走重建路徑，改為驗證候選流程） | 更新後全數通過 |
| T9 | verify | 在測試副本上跑相關測試（需使用者同意 GPU 負載）；比對正式 `clinic.db` 前後雜湊 | 全數通過；雜湊前後一致 |
| T10 | test + impl（r2） | API 測試：列表、核准（含 stale 409）、駁回（缺 reason 422 且 DB 無變化）、未設定 `REVIEW_PHYSICIAN` 拒絕 | 測試先失敗、實作後通過 |
| T11 | verify（r2） | 前端在副本服務上實測：未填原因無法駁回；核准/駁回後狀態正確；正式庫雜湊不變 | 實測紀錄留存；需使用者同意啟動副本服務 |

## 4.1 正式庫遷移程序（r2 明定）

1. 遷移前先回報使用者，取得**明確確認**（不得以本計畫的 PASS 代替）。
2. 先備份：`cp clinic.db clinic.db.bak-<日期>`，並記錄備份檔的 SHA-256。
3. 執行遷移並再次比對雜湊與資料列數，結果寫入 SUMMARY。
4. 遷移失敗時以備份還原，並回報。

## 5. 驗收

- T1–T4 全部通過，且是先失敗後通過（有紀錄）。
- 既有測試中「直寫 live」的假設已依 T8 更新；其餘行為（快照格式、保留註記、`generate_tree` 驗證）不退化。
- 正式 `clinic.db` 在測試前後雜湊一致（沿用 `test_real_llm_batch.py` 的前後比對）。
- 摘要中 `trees_skipped` 與新狀態有正確計數。

## 6. 風險與注意

- **行為變更**：診所樹不再自動生效，每筆都要醫師核准。這會增加審核量，需要使用者確認審核人力。
- **遷移會改正式 `clinic.db`**：必須經使用者確認後才執行，且要先備份。
- **簽署基準**：`prod.sha256` 與目前資料庫不同（見 Phase 13 相關決定）。本階段不會改寫基準檔。
- **候選稿需要 LLM**：夜間批次已在使用本地 LLM，每晚的樹數量會影響 GPU 負載，以 `max_trees` 限制。
- **stale 規則**：候選產生後若 live 內容已被其他流程改動，approve 會被拒絕，需要重新產生候選。

## 7. 需要使用者決定（執行前）

1. ~~診所樹是否也要改走同樣的審核佇列？~~ **已決定：是**（2026-12-14，使用者）。
2. 審核入口是否需要網頁 UI？（**已決定：要**，2026-12-14，使用者；見 r2。）
3. 遷移（`clinic.db` 新增表）的執行時機與備份方式。（**執行前必須再次確認**，本階段只在副本上驗證。）

## 8. 執行流程（herdr-team）

1. Claude 撰寫規劃稿（r0 已完成，r1 為範圍變更）。
2. agy 進行 PLANCHECK（r1 需重新複核，產出 `70-PLANCHECK-r1.md`）。
3. 只有 agy 複核後判定 `PASS`，才進入執行。**Claude 不得自行標記 PASS。**
4. 執行後由 Claude 依 SUMMARY 核對並重跑測試（UAT）。
