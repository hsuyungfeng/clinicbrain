# Phase 72 PLAN：動畫引擎改版（第二、三場景、皮節版型、駁回原因）

日期：2026-12-16　規劃：Claude　審查／預檢／執行：agy　驗收：Claude　狀態：規劃中（待 PLANCHECK）

## 0. 背景（已查證）
- 2026-12-16 使用者審三支自動草稿（腸胃炎、帶狀皰疹、癬），駁回兩支，原因是第一場景版型錯誤。第一場景已在本次對話中修好，**不在本 phase 範圍**，相關改動都在 `src/visual/autodraft.py`，含目錄鎖定、ICD 器官推斷、`invalid_organ_system`、`scene1_mismatch`、`missing_red_flag`。
- 對照三支影片的第二、三場景後，發現下列問題必須修改 `src/web/static/visual_engine.js`：
  - 第二場景 `contrast`（`side_by_side`）右側是 3×5 綠點陣，病人看不懂。
  - 第三場景 `timeline` 在 `connectors=none` 時，標題文字取自固定字串（`visual_engine.js` 約第 963 行，`none` 對應的三句），每種病都一樣。
  - 第三場景沒有醒目的就醫警訊：目前只放在底部的 warning 標籤與說明文字裡，這是不改引擎的暫行做法。
  - 帶狀皰疹的 `nerve_regeneration` 修復圖（約第 1126 行附近）中，「感覺神經主幹」文字與線條重疊。
  - 目前沒有呈現「神經節→皮節」或神經走向的版型。帶狀皰疹暫時用 `skin_barrier` 加上「感覺神經」標籤來近似。
- 動畫審核頁的駁回沒有記錄原因：`POST /api/v1/admin/visuals/{asset_id}/reject`（`src/api/routes/admin/visuals.py:193`）、批次 `POST /visuals/batch`。FAQ 已在 Phase 69 做到駁回必填原因，本 phase 比照辦理。
- **全站重渲染**：`src/visual/video_queue.py:50 _visual_engine_salt()` 以 `visual_engine.js` 的 SHA-256 作為快取鹽，**引擎任何修改都會讓約 400 支影片的快取失效**。舊 mp4 仍會繼續播放，但會被排入重渲染。後台網頁也用同一支引擎即時繪製，改壞了會同時影響全部卡片。

## 1. 使用者已確認的決定（2026-12-16）
1. 引擎改動**一次合併成一個 commit**，只觸發一次全站重渲染。重渲染期間暫時把夜間 `video_render_limit` 從 10 提高到 30（`prefect.yaml`），全部更新完再調回 10。
2. 4B 圖示用**固定小圖庫**：約 12 個內建 SVG 圖示（水杯、透氣鞋襪、禁止抓、洗手、口罩、藥膏、休息、飲食、運動、醫師、溫度計、疫苗）。草稿只能從清單中挑選，不得自由產生圖示。
3. 駁回原因用**固定選項**：第一場景版型不符、器官或部位錯誤、文字截斷或重疊、醫學內容錯誤、警訊缺失或錯誤、其他。
4. 皮節版型涵蓋**神經沿線疾病**：一套「神經路徑＋受影響區域」版型，參數可指定帶狀皰疹（皮節）、坐骨神經痛、三叉神經痛、腕隧道症候群。

## 2. 任務

### T1 第二場景文字卡＋圖示（4A＋4B）
- `contrast` 新增選填參數 `right.points`：2–3 項，每項不超過 12 字，例如「少量多次喝電解質水」。另新增選填參數 `right.icons` 與 `left.icon`，值只能是圖庫列舉。
- 有 `right.points` 時，右側改畫文字卡（每張卡＝圖示＋一句做法），取代綠點陣；沒有時維持現狀，舊 IR 畫面不變。
- 同步修改三處：`src/visual/blueprints.py` 的規格、`autodraft_ir.shape_scene2_contrast_params`（超過字數就退回，不得截斷，沿用本日修正的做法），以及 JS 的 `BLUEPRINTS` 登錄與 sanitize（約第 3833、4190 行）。
- 提示詞（`autodraft.py` 第 9 條疾病規則）改成要求填寫 `right.points` 與 `icons`。

### T2 第三場景警訊卡與標題（5、bug 3）
- `timeline` 新增選填參數 `red_flags`：1–3 項，每項不超過 10 字。有值時，最後階段改畫紅色「這些情況請儘速就醫」警訊卡。
- 新增選填參數 `stage_notes`：3 句，每句不超過 24 字。有值時取代 `connectors=none` 的固定標題文字；沒有時維持原本的固定文字。
- 疾病主題的 `enforce_scene1`（或改名）要求 `red_flags` 不得為空，取代目前「底部 warning 標籤」的暫行檢查。

### T3 帶狀皰疹神經圖文字重疊（bug 2）
- 調整 `nerve_regeneration` 標籤的座標或底框，讓文字不壓到線條。以截圖比對修改前後。

### T4 神經路徑版型（第 6 項）
- 新增第一場景版型 `nerve_pathway`。參數：`nerve`（列舉：`dermatome_thoracic`、`sciatic`、`trigeminal`、`median_carpal`）、`origin_label`、`region_label`、`lesion_label`、`step_labels`（3 項）。
- 畫面為人體輪廓＋神經走向＋受影響區域高亮，帶狀皰疹要呈現「病毒潛伏於神經節→沿皮節出現帶狀水泡」。
- 註冊位置：`blueprints.py`、`autodraft_ir.VALID_SCENE1_BLUEPRINTS`、JS 的 draw 函式與登錄表。
- 目錄沒有、但 ICD 為 B02（帶狀皰疹）、M54.3/M54.4（坐骨神經痛）、G50.0（三叉神經痛）、G56.0（腕隧道症候群）的主題，第一場景改用 `nerve_pathway`。若 36 病目錄中帶狀皰疹的設計要改用新版型，需改目錄 JSON。**目錄屬醫師設計，修改前先徵求使用者同意。**

### T5 動畫駁回原因（第 5 項）
- 後端：單筆與批次駁回都要求 `reason_code`（上述 6 個固定選項）。選「其他」時 `reason_text` 必填且至少 4 字。缺少就回傳 422，且不寫入任何資料。
- 儲存：`visual_assets.metadata` 加上 `review_reasons` 陣列（時間、代碼、文字、審核者）。**不改 schema**，優先沿用 metadata JSON。若 agy 預檢認為需要獨立紀錄表，先回報 Claude。
- 前端：在 `src/web/static/` 的動畫審核頁，駁回時跳出原因表單，固定選項必選；批次駁回可以整批套用同一原因。
- 回饋：`autodraft` 重新產生同一主題時，讀取最近一次的駁回原因，轉成自癒提示加入提示詞。例如「上次駁回原因：器官錯誤，請確認 organ_system」。

### T6 重渲染排程
- 引擎合併後，`prefect.yaml` 的 `video_render_limit` 暫時改為 30 並重新部署。在 `notes` 或 HANDOFF 記錄「全部更新完後調回 10」的條件與日期。
- 確認夜間的時間預算與 GPU 溫度可以承受，對照 `TWstock/logs/gpu_sampler.log`。

## 3. 測試與驗收
- 單元測試：新參數的形塑、規格、字數退回、舊 IR 相容（不帶新參數的 IR 輸出不變）、`red_flags` 檢查、駁回原因 API（缺原因時回 422 且資料庫無變化）、回饋提示。
- 瀏覽器測試：沿用 `tests/test_visual_engine_browser.py`、`test_nextgen_visual_engine.py`、`test_visual_engine_motion.py` 的模式，新增文字卡、警訊卡、`nerve_pathway` 的繪製測試，並在 800×510 安全區內不重疊。
- 回歸測試：`tests/test_visual_*.py`、`tests/test_harness_optimizer.py`、`tests/test_visual_golden_49.py` 全部通過。已知 2 個既有失敗不算：`test_approved_only_100_percent_clean` 的固定數量、`test_clinic_faq_approval_never_creates_general_rows` 的 `REVIEW_PHYSICIAN`。
- 實際渲染：以三個測試主題（腸胃炎、帶狀皰疹、癬）在**副本資料庫**渲染，截取三個場景的畫面附在 SUMMARY，由 Claude 在 UAT 時逐張核對。
- **測試執行（Hermes，2026-12-16 使用者指定）**：agy 完成執行並寫好 SUMMARY 後，由 Claude 派工給 Hermes，執行本節列出的單元、瀏覽器與回歸測試指令，結果寫入 `72-TEST.md`（逐條列出指令、通過與失敗數、失敗摘要）。Hermes 只負責跑測試，不改程式，也不做驗收。瀏覽器測試會用到 Playwright，不要和影片渲染或其他瀏覽器測試同時執行：12/16 15:46 主機硬當機時，這兩者正好同時在跑，原因尚未查明。
- 驗收指令（Claude 在 UAT 重跑）：`.venv/bin/python -m pytest -q tests/test_visual_*.py tests/test_harness_optimizer.py tests/test_visual_scene1_rules.py`

## 4. 風險
- **全站外觀變動**：引擎改動會影響全部約 400 張卡片的網頁即時繪製。合併前必須跑完瀏覽器測試，並抽樣截圖 5 種常見版型，與修改前比對。
- **GPU 負載**：每晚 30 支、每支約 2 分鐘，約需 60 分鐘。12/16 曾因 MI50 風扇未接而過熱掉線，現已接回，執行期間觀察溫度。
- **醫療內容**：警訊與做法文字由 LLM 產生，仍需醫師審核才能發布；本 phase 不改變審核要求。
- **目錄真值**：`primary_care_36_catalog.json` 為醫師設計，T4 若要修改，須先取得使用者同意。

## 5. 不在範圍內
- 第一場景規則（已完成）、FAQ 駁回（Phase 69）、影片旁白配音。
- 不寫入正式 `clinic.db`：測試與渲染都在副本進行，正式重新產生由 Claude 另行執行。
- 不重簽 `prod.sha256`；未經使用者同意不 push。

## 6. PLANCHECK 收斂（2026-12-16，Claude 整理；agy 結論 PASS、0 阻斷）
- **D1 目錄修改**：**使用者已於 2026-12-16 同意**，`primary_care_36_catalog.json` 中 B02.9 帶狀皰疹（`icd-b029-herpes-zoster`）的第一場景改用 `nerve_pathway`（`nerve=dermatome_thoracic`）。只改這一筆，其餘 35 筆不動。若目錄受 SHA-256 基準或黃金集保護（如 `prod.sha256`、`test_visual_golden_49`），**不得自行重簽**，先回報 Claude。
- **D2 渲染上限**：使用者已在 2026-12-16 同意暫時調到 30（見第 1 節）。執行時由 Claude（不是 agy）修改 `prefect.yaml` 並重新部署，期間對照 `TWstock/logs/gpu_sampler.log` 觀察 MI50 溫度。全部更新完後調回 10。
- **D3 審核閘門**：維持「未核准不發布」。pending 只供後台預覽（沿用 commit 753a310 的行為）。
- **D4 副本服務 port**：前端實測一律用 `8012` 搭配副本 DB（`cp clinic.db /tmp/clinic_p72_copy.db`）。**更正 PRECHECK**：`8002` 是 clinicbrain 正在運作的 API（`/api/v1/visual/...` 回應 200），不是 hermes-api，絕對不可使用或重啟。
- **D5 串行執行**：Hermes 與 agy 跑瀏覽器測試時一律逐個執行。執行前先檢查 `pgrep -af 'playwright|chrom|ffmpeg'`，有其他行程就等它結束再跑。
