# Phase 71 PLAN：夜間自動產生新動畫的來源與觸發

## 背景（已查證）
- 夜間影片階段目前只渲染既有快取：12/15 日誌 `video_render_stage_completed: rendered 0, skipped 398`（`cache_hit_ir_unchanged`）。
- 夜間已有「視覺草稿」階段 `--enable-visual-autodraft`（`scripts/run_nightly_batch.py`），預設關閉；`--max-visual-autodraft` 預設 3。
- 12/15 批次日誌 `batch_start` 未啟用此階段，且 `src/batch/prefect_flows.py` 的 `nightly_batch_flow` 沒有傳入此旗標，所以目前沒有新來源被使用。
- 來源查詢：`src/visual/autodraft.py::find_trees_missing_visual_assets`，唯讀查得 **36 棵已核准推理樹缺少動畫**（已核准樹共 89 棵）。

## 目標
夜間對「已核准、尚無動畫」的推理樹自動產生動畫草稿，數量有上限，產出進入醫師審核佇列，**不自動發布**。

## 任務
1. **Prefect 參數**：`nightly_batch_flow` / `nightly_batch_task` 新增 `enable_visual_autodraft`（預設 `False`）與 `max_visual_autodraft`（預設 3），轉換為 `--enable-visual-autodraft` 與 `--max-visual-autodraft N`。
2. **部署設定**：`prefect.yaml` 的 03:30 部署設定 `enable_visual_autodraft: true`、`max_visual_autodraft: 3`（上限待使用者確認）。改動後以 `PREFECT_API_URL=http://127.0.0.1:4200/api prefect deploy --name clinicbrain-nightly-batch` 套用（需使用者確認）。
3. **審核閘門**：草稿必須經 `autodraft_tree_to_pending` 寫為 pending；未經醫師核准不得發布。需確認 `autodraft` 路徑是否套用 `medical_safety`（DX-4 等規則）與審核狀態。
4. **渲染**：草稿產生後，同一晚的影片階段需能渲染新動畫；確認 `time_budget_seconds`（3600）足夠，且不超過 LLM 鎖與黑窗限制。
5. **測試**：(a) 旗標正確傳入 argv（有/無）；(b) 在隔離 DB（不得碰正式 `clinic.db`）中，草稿只寫 pending、不超過上限、不覆寫既有資產（`already_exists`）；(c) 缺來源時回傳 0 筆、不報錯。

## 驗收
- 夜間日誌出現 `visual_autodraft_planned` / 草擬數量 ≤ 上限，且 `errors: 0`。
- 新草稿在 `visual_assets` 為 pending，醫師審核佇列可見；未核准前不出現在對外查詢。
- 隔離測試全部通過；正式庫雜湊不因測試而改變。

## 風險與決策
- **GPU 穩定性**：12/15 因 llama-server 與 amdgpu 異常當機。新增 LLM 負載（每晚草擬）會增加風險。建議上限從 3 開始，觀察數日後再調整。
- **醫療內容**：草稿來自已核准的推理樹，但動畫內容仍需醫師確認；本計畫不改變審核要求。
- **決策（待使用者）**：(a) 每晚上限 N（建議 3）；(b) 草稿是否都需醫師核准後才渲染（建議是，渲染前先核准）。

## 不在範圍內
- 不修改 `faq_read_guard`、不修改正式 `clinic.db`、不重簽 `prod.sha256`、不 push（除非另行要求）。
