# Phase 73 PLAN：補 Phase 72 的瀏覽器測試缺口

日期：2026-12-16　規劃：Claude　審查／預檢／執行：agy　驗收：Claude　狀態：規劃中（待 PLANCHECK）

## 0. 背景（已查證）

- Phase 72 已合併並 push（`50154fd` 引擎、`becd16c` 文件、`b74490a` 排程；`origin/main`=`b74490a`）。
- Phase 72 PLAN §3 要求「新增文字卡、警訊卡、`nerve_pathway` 的繪製測試，並在 800×510 安全區內不重疊」。
  `git diff 8d41eea..becd16c -- tests/` 顯示**未新增任何瀏覽器測試檔**，新增的皆為單元測試。
- 這三項改由 Claude 在 72-UAT 第五節以手動 Playwright 繪製與量測驗證通過（截圖 `screens/uat2_*.png`），
  但**沒有留下可重複執行的自動化測試**：日後引擎再改動時，這三項不會被擋下。
- 既有可沿用的模式：`tests/test_visual_engine_browser.py`（`_create_test_html` / `_setup_page` /
  `test_visual_engine_bounding_boxes_and_safe_zone` 的 `check_bounds_script`）、
  `tests/test_nextgen_visual_engine.py`、`tests/test_visual_engine_motion.py`。
- 既有泛用邊界測試會迭代 `BLUEPRINTS` 全部鍵，但**只用預設參數**（`params: null`），
  因此 Phase 72 的新參數（`points`／`icons`／`red_flags`／`stage_notes`）在 CI 中從未被繪製過。

## 1. 範圍

**只新增測試，不改 `src/`。** 若測試揭露引擎缺陷，先回報 Claude，不得自行修改引擎。

- 產出單一新檔 `tests/test_visual_engine_phase72_browser.py`，沿用上述既有 harness 模式。
- 不改既有測試檔，不放寬既有斷言。

## 2. 任務

### T1 第二場景文字卡＋圖示（`contrast`）

以帶 `right.points`（3 項）、`right.icons`（3 個圖庫值）、`left.icon` 的參數掛載並於 u=0／0.5／1 繪製，斷言：

1. 三項 `points` 文字**實際出現在 SVG 內**（逐項比對 `textContent`，不可只數元素數量）。
2. 三個 `icons` 對應的圖形元素存在且可見（`opacity > 0.01`、寬高 > 0.1）。
3. 所有元素落在 `[5, 795] × [5, 505]`，`text` 元素 `y2 <= 411`。
   **例外**：字幕（caption）本身與頁碼徽章屬引擎既有設計，位於安全區下方，判定時需排除，
   排除方式以元素是否屬字幕群組判斷，不得以「文字內容相符」硬編碼排除。
4. console error 數為 0。

### T2 第三場景警訊卡（`timeline`）

以帶 `milestones`（3 項）、`red_flags`（3 項）、`stage_notes`（3 項）的參數繪製，斷言：

1. 三項 `red_flags` 文字實際出現。
2. 警訊卡在**時間軸之上**：警訊卡矩形的 `y2` 小於第一個里程碑節點的 `y1`（不可重疊）。
3. `stage_notes` 當期文字出現於頁首區。
4. 邊界與安全區、console error 同 T1。

### T3 `nerve_pathway` 版型

以 `dermatome_thoracic` 加上 `origin_label`／`region_label`／`lesion_label`／`step_labels` 繪製，斷言：

1. 四個標籤文字實際出現。
2. `region_label` 與 `lesion_label` 所在的紅框**不與字幕框重疊**（紅框 `y2` 小於字幕框 `y1`）。
   此即 72-UAT 修掉的瑕疵（`778516a`），需有自動化測試守住。
3. 邊界與安全區、console error 同 T1。

### T4 參數名稱錯誤不應靜默落回預設

72-UAT 備註記錄：`timeline` 誤用 `steps`（正確為 `milestones`）時不會報錯，會靜默落回預設里程碑
（「術後初期」「微血管長入」等手術用語），在疾病主題上是錯誤內容。

- 本任務**只新增一個描述現況的測試**（傳入 `steps` 時里程碑等同預設值），標記其為現況而非期望行為，
  並在 SUMMARY 說明。**不得修改引擎行為**；是否要改為拒絕未知參數由 Claude 與使用者另行決定。

## 3. 測試與驗收

- 新檔單獨執行：`.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_visual_engine_phase72_browser.py`
- 回歸：`.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_visual_*.py tests/test_harness_optimizer.py tests/test_admin_api.py tests/test_refresh_video_cache_salt.py`
  只容許既有失敗 `test_approved_only_100_percent_clean`、`test_clinic_faq_approval_never_creates_general_rows`。
- 驗收由 Claude 重跑上述兩條指令並逐項核對斷言，產出 `73-UAT.md`。

## 4. 執行限制

- **串行執行**：執行前先檢查 `pgrep -af 'playwright|chrom|ffmpeg'`。除開機常駐的 Firecrawl
  chromedriver／headless chromium（父行程 `docker.sh`、`node dist/api.js`）外，有其他行程就等它結束。
- **不得與影片渲染並行**：夜間批次 `clinicbrain-nightly-batch` 03:30、`clinicbrain-video-render` 05:00。
  Phase 72 PLAN 記載 12/16 15:46 主機硬當機時，Playwright 與渲染正好同時在跑，原因未明。
- 不得開啟或寫入任何資料庫（本 phase 全部在記憶體與暫存 HTML 內完成）。
- 不得 push，不得 merge；每完成一個任務就 commit。

## 5. 不在範圍

- 修改 `src/web/static/visual_engine.js` 或任何引擎行為。
- `video_render_limit` 調回 10（待 `data/videos` 無過期 meta 後另行處理）。
- 既有失敗 `test_approved_only_100_percent_clean` 的修復。
