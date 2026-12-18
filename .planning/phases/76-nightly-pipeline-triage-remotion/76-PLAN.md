# Phase 76 PLAN (v2)：夜間全自動管路（統一 Qwen4）、pending 綠黃分流與視覺引擎／Remotion 雙軌升級

日期：2026-12-18　規劃：Planner (`agy`, `w8:p2`)　審查：PlanChecker (`Claude`, `w8:p3`)　執行：Executor (`agy`, `w8:p4`)　驗收：Tester (`Hermes`, `w8:p5`)　狀態：APPROVED（PlanChecker 核可，已補齊 C1–C2，派發 Executor 開工）

---

## 0. 三行開工對齊（已由使用者透過 `/grill-me` 確認）

- **要成立什麼（最終狀態）**：
  1. **夜間全自動順跑＋統一 Qwen4（76A）**：`gap_check` 前置至 `plan_faq` 前當天閉環；`visual_autodraft` 具備明確保留時間窗（`visual_reserved_seconds=600.0`）不被前面階段餓死；`BatchStage` 支援 `always_run=True` 使 `video_render` 與 LLM 早退解耦；`reel_script.py` 移除 `"Ornith-1.5-35B"` 硬編碼，沿用 `src/pageindex/llm_client.py` `/v1/models` TTL 快取動態對接本機 `Qwen4-35B-A3B`。
  2. **`pending` 視覺卡＋FAQ 雙軌綠／黃自動分流與一鍵批次核准（76B）**：
     - 視覺卡：`compliance_ok is True` 且 `alignment_score_raw >= ALIGNMENT_THRESHOLD`（`0.85`）→ **🟢 綠燈**；其餘 → **🟡 黃燈**（附原因）。
     - FAQ：`validate_single_faq(..., check_dosage=True, require_doctor_warning=True)` 全過且 `not is_answer_thin(q, a)` → **🟢 綠燈**；其餘 → **🟡 黃燈**。
     - 管理後台兩邊皆提供「🟢 一鍵批次核准目前綠燈項」，點擊前彈出**筆數＋主題摘要清單**確認對話框（嚴守醫師手動核准紅線）。
  3. **動畫畫面雙軌升級（76C）**：拋光既有網頁即時引擎 `visual_engine.js`（平滑 easing、版面階層、字幕安全區）；新增獨立 `video_remotion/` 30fps Remotion 模板（預設後端維持既有渲染確保零回歸，設為 `remotion` 時啟用，缺 Node 或 CLI 失敗皆自動降級既有引擎並記 warning）。
  4. **Qwen4 副本庫 5 題 A/B 實測（76D）**：使用 `scripts/clinic_db_dump.py restore` 建立隔離臨時副本庫，抽測 5 題舊資產（含低分／🟡 黃燈）產出對照報告供使用者審閱。
- **不能碰什麼（不可逆紅線）**：
  - 開發與測試全程使用**隔離副本庫**，**嚴禁修改或寫入正式庫 `clinic.db`**（前後 SHA-256 必須 `UNCHANGED_OK`）。
  - 嚴禁放寬醫療合規詞庫、嚴禁繞過醫師手動核准（絕不自動 `approve`）。
  - 嚴禁未經使用者核准執行：修改 `clinicbrain-nightly.service` `ExecStart`、重啟 8000 埠服務、安裝外部 npm 套件至正式環境、`git commit` / `git push` 或修改他人 untracked 檔。
  - 本次新增／修改之前端程式段一律使用 `textContent`（禁止 `innerHTML`），維持 `/admin` 嚴格 CSP（禁止 inline `<script>`）。
- **怎麼驗收與測試**：
  - 唯讀回歸＋正式庫零寫入驗證：`~/Desktop/scripts/safe_pytest_verify.sh --repo ~/Desktop/clinicbrain --db clinic.db -- tests/`（全量 `tests/` 作為最終閘門，含新舊所有批次、視覺與合規測試；須 `pytest_exit=0` 且 `DB post-hash` 為 `UNCHANGED_OK`）。
  - 紅線與工作樹檢查：`python3 ~/Desktop/scripts/harness_guard.py --repo ~/Desktop/clinicbrain --check-git --check-phi-hash`。
  - 視覺升級與 Remotion MP4：無頭瀏覽器逐場景截圖目視檢查＋`ffprobe` 確認 `h264/yuv420p`、30fps 與正確時長／幀數。

---

## 1. 分階段任務規格（修訂版，逐項回應 B1–B4 與 S1–S5）

### Workstream 76A：夜間全自動管路順跑 ＋ 統一對接 Qwen4
- **涉及模組**：`src/batch/runner.py`、`scripts/run_nightly_batch.py`、`src/visual/reel_script.py`、`tests/test_visual_autodraft_nightly.py`、`tests/test_phase74_faq_gap_pipeline.py`
- **終態契約**：
  1. **雙層預設與測試相容（回應 B1 + R2）**：
     - `BatchConfig`：**維持 `enable_visual_autodraft: bool = False`、`skip_video_render: bool = True`**、並將 `max_visual_autodraft: int = 5`（不破壞 15+ 個既有 `run_batch` 單元測試、`tests/test_visual_autodraft_nightly.py:274` 與 `tests/test_prefect_flows.py:246` 之隔離預設；`src/batch/prefect_flows.py:120` 亦同步維持預設 `False` 不變）。
     - `scripts/run_nightly_batch.py`（實際夜間生產 CLI 入口）：預設開啟 `enable_visual_autodraft=True`（提供 `--disable-visual-autodraft` 關閉開關，保留舊 `--enable-visual-autodraft` 為相容 no-op），並新增 `--enable-video-render` 讓夜間腳本顯式開啟渲染。
     - **需使用者另行核准的部署項**：`clinicbrain-nightly.service` `ExecStart` 加入 `--enable-video-render` 屬常駐服務部署變更（`AGENTS.md §0.1`），不在本階段擅自修改，待驗收通過後請使用者確認套用。
  2. **`gap_check` 前置同輪閉環（回應 S1）**：
     - `_BATCH_STAGES` 將 `gap_check` 移至 `plan_faq` 之前，當天抓到的 `ctx.gap_uncovered_topics` 當次即進入 `plan_faq` → `generate_faq` → `autofill_answers` 閉環（同時維持寫入 `snapshot_dir/gap_uncovered_topics.json` 之跨次相容性）。
     - 同步更新 `tests/test_phase74_faq_gap_pipeline.py` 過時註解並新增「同輪閉環」測試。
  3. **`visual_autodraft` 保留時間窗 ＋ `video_render` `always_run` 解耦（回應 B2）**：
     - `BatchConfig` 新增 `visual_reserved_seconds: float = 600.0`（實際保留值為 `min(cfg.visual_reserved_seconds, cfg.time_budget_seconds * 0.25)`；若 `enable_visual_autodraft=False` 則保留值為 `0.0`）。
     - `BatchContext` 層級明確定義：
       - `ctx.llm_budget_exhausted()`（位於 `src/batch/runner.py:BatchContext`）：僅在 `cfg.enable_visual_autodraft` 為 `True` 時以 `time_budget_seconds - reserved_seconds` 判定；當 `cfg.enable_visual_autodraft` 為 `False` 時直接等價於 `ctx.budget_exhausted()`（確保 `test_batch_runner.py:321` 的 `budget_exhausted` 早退斷言 100% 不變）。
       - 前置 LLM 階段（`generate_faq` / `rebuild_trees` / `autofill_answers` / `patient_prefill`）各自開頭與迴圈檢查 `ctx.llm_budget_exhausted()`；若因保留時間窗觸發（尚未達完整 `time_budget_seconds`），該階段回傳 `False`（僅結束本階段、設 `ctx.pre_visual_budget_reached = True` 讓後續前置 LLM 階段跳過），直達 `_stage_visual_autodraft`。
       - `_stage_visual_autodraft` 檢查完整 `ctx.budget_exhausted()`，超過完整預算才設 `summary.status = "budget_exhausted"` 並回傳 `True`。
     - `BatchStage` 新增 `always_run: bool = False` 欄位；將 `video_render` 標記為 `always_run=True`。當前面階段因 `llm_unavailable` 或 `budget_exhausted` 回傳 `True` 早退時，`run_batch` 跳過其餘非 `always_run` 階段，但仍會執行 `always_run=True` 的階段（`video_render` 內仍受 `skip_video_render` / `dry_run` 保護）。
     - **`BatchSummary.status` 語意不變**：維持「LLM 管線停止原因」（`"ok"` / `"llm_unavailable"` / `"budget_exhausted"`），確保 `tests/test_batch_runner.py` 與 `tests/test_run_nightly_batch_cli.py` 既有早退斷言完全相容；`videos_rendered` / `videos_skipped` / `videos_failed` 獨立回報影片渲染成果。
  4. **統一對接本地 Qwen4 模型（回應 S3 + R3）**：
     - 在 `src/pageindex/llm_client.py` 新增單一公開輔助函式 `get_active_model_id(base_url: Optional[str] = None) -> Optional[str]`（重用既有的 `/v1/models` 查詢與 TTL 快取；僅供 `src/visual/reel_script.py` 呼叫，不影響既有其他呼叫端，已列入跨模組影響清單）。
     - `src/visual/reel_script.py` 移除 `"model": "Ornith-1.5-35B"` 硬編碼，改呼叫 `get_active_model_id()`；若回傳 `None`（查無模型或本地端點離線），優雅降級回既有的確定性 `ReelScript`（`source="fallback"`）。

### Workstream 76B：`pending` 視覺卡 ＋ FAQ 雙軌綠／黃自動分流與一鍵批次核准
- **涉及模組**：`src/api/routes/admin/visuals.py`、`src/api/routes/admin/faqs.py`（或對應路由模組）、`src/web/static/index.html`、`src/web/static/app.js`
- **終態契約**：
  1. **視覺卡分流契約（回應 B3）**：
     - 內部對齊分數嚴格維持 **0.0–1.0**，門檻直接引用 `src/visual/harness_optimizer.py:ALIGNMENT_THRESHOLD`（`0.85`）。
     - `compliance_ok` 明確由三項機械條件共同判定：`validate_ir(ir_dict)` 0 錯誤 **且** `score_visual_ir_alignment(...)` 的 `neg_hits == 0` **且** `validate_visual_text(...)` 對所有場景標題／字幕／label 全數通過。
     - 綠燈判定：`compliance_ok is True and alignment_score_raw >= ALIGNMENT_THRESHOLD` → `triage_tier = "green"`；否則 `"yellow"`，並於 `triage_reasons` 列出具體違規或低分原因。
     - API 欄位同時輸出 `alignment_score_raw`（0.0–1.0 float）與 `alignment_score`（`round(alignment_score_raw * 100)`，0–100 int，專供 UI 顯示），並支援 `triage=all|green|yellow` 篩選。
  2. **FAQ 分流契約（回應 B4 + R1 — 醫療合規紅線）**：
     - 固定以正確簽章 **`validate_single_faq({"question": q, "answer": a}, check_dosage=True, require_doctor_warning=True)`** 檢核，**且** `not is_answer_thin(q, a)` → `triage_tier = "green"`；否則 `"yellow"`，並回傳具體 `triage_reasons`（須於測試中 mock 驗證確實帶入 `check_dosage=True, require_doctor_warning=True`）。
     - 支援 `triage=all|green|yellow` 篩選。
  3. **管理介面（回應 B4 與 S2）**：
     - 視覺卡與 FAQ 待審頁皆顯示「🟢 滿分無違規（N）」／「🟡 需醫師重點看過（M）」分流標籤與篩選，並附「🟢 一鍵批次核准目前綠燈項」按鈕。
     - 點擊批次核准前**必須**彈出確認對話框，列出「總筆數＋即將核准的主題／題目摘要清單」，醫師確認後才送出批次核准 API，且前端必須核對回應之 `success_count` 才回報成功。
     - 本次新增／修改之 JS 程式碼**嚴禁使用 `innerHTML`**（全面使用 `textContent` 與 DOM API；靜態檢查針對本次 diff 新增段驗證，不誤觸既有舊碼 6 處）。
- **驗收測試**：新增 `tests/test_phase76_pending_triage.py`，必測邊界：
  - 視覺卡：`alignment_score_raw=0.84` → yellow、`0.85`（且 `compliance_ok=True`）→ green；`0.95` 但 `neg_hits > 0` 或 `validate_ir` 失敗 → yellow。
  - FAQ：含用藥劑量句、缺就醫警訊、含簡體字、含價格、含禁詞、佔位／過短答案 → 全部必為 yellow；全部合規且有實質回答 → green。

### Workstream 76C：動畫質感雙軌升級（`visual_engine.js` 拋光 ＋ Remotion 30fps 模板）
- **涉及模組**：`src/web/static/visual_engine.js`、`src/visual/video_queue.py`、新增獨立 `video_remotion/`
- **終態契約（回應審查重點 4 補充條件）**：
  1. `visual_engine.js`：不破壞既有 blueprint 註冊與公開介面，優化轉場 easing、排版層級與字幕防重疊安全區。
  2. `video_remotion/`：獨立 Remotion 專案吃既有 `ir_json` + `reel_script` JSON，產出 30fps `h264/yuv420p` MP4（含固定免責聲明與 `https://doctor-toolbox.com/` CTA）；`package.json` 鎖定 Remotion 版本、`node_modules/` 列入 `.gitignore`（正式安裝 npm 套件前須經使用者確認）。
  3. `video_queue.py`：預設後端維持既有渲染（`legacy`）確保零回歸；切換 `remotion` 時，無論「缺少 Node/Remotion」或「Remotion CLI 執行失敗（非 0 exit code）」皆自動優雅降級回既有引擎並記錄 warning。

### Workstream 76D：Qwen4-35B-A3B 副本庫 5 題 A/B 實測（回應 S4）
- **終態契約**：
  - 測試腳本透過 `tempfile.TemporaryDirectory()`（0o700 私有暫存目錄，結束自動清除，不污染工作樹）搭配 `python scripts/clinic_db_dump.py restore --dump db/clinic_dump.sql --out <tmp_dir>/clinic_p76_ab.db` 建立隔離副本庫（絕不開啟正式 `clinic.db` 寫入），執行前後比對正式 `clinic.db` SHA-256 確認未變。
  - 挑選 5 個代表性低分／🟡 黃燈舊主題以本機 `Qwen4-35B-A3B` 重產草稿，輸出前後對照報告（耗時、合規一次通過率、`alignment_score_raw` 變化、文案對比）供使用者決定是否套用至正式庫。

---

## 2. 跨模組影響清單（C1）與既有 CLI 測試處理（C2）

### C1. 跨模組介面影響表
| 模組 | 變更性質 | 受影響呼叫端／消費端 | 相容性保證 |
| :--- | :--- | :--- | :--- |
| `src/pageindex/llm_client.py` | 新增公開函式 `get_active_model_id(base_url=None) -> Optional[str]` | `src/visual/reel_script.py`（唯一新增消費端） | 純新增公開函式，既有 `local_llm_call` / `_resolve_endpoints` 零變動；查無模型回 `None` 觸發 `reel_script` 確定性 fallback |
| `src/visual/reel_script.py` | `_default_ornith_call` 改讀 `get_active_model_id()`，移除 `"Ornith-1.5-35B"` 硬編碼 | `src/visual/raea_pipeline.py`、`video_remotion/` | 回傳型別 `ReelScript` 不變；`None` 時自動降級 `source="fallback"` |
| `src/batch/runner.py` | `BatchStage.always_run`、`BatchConfig.visual_reserved_seconds=600.0`、`BatchContext.llm_budget_exhausted()`、`gap_check` 前置 | `scripts/run_nightly_batch.py`、全量 `tests/test_batch*.py` | `BatchConfig` 維持 `enable_visual_autodraft=False`、`skip_video_render=True`；`enable_visual_autodraft=False` 時 `llm_budget_exhausted()` 等價 `budget_exhausted()`；`BatchSummary.status` 語意不變 |
| `scripts/run_nightly_batch.py` | CLI 預設開啟 `enable_visual_autodraft=True`（附 `--disable-visual-autodraft`）與新增 `--enable-video-render` | `tests/test_run_nightly_batch_cli.py`、`clinicbrain-nightly.service`（不擅改 `ExecStart`） | 保留 `--enable-visual-autodraft` 相容 no-op；CLI 測試依 C2 明確處理 |
| `src/api/routes/admin/visuals.py` & FAQ 路由 ＋ `src/web/static/{index.html,app.js,visual_engine.js}` | 新增 `triage_tier` / `triage_reasons` / `alignment_score` / `alignment_score_raw` / `compliance_ok` 與 `triage` 篩選；前端新增分流與批次核准確認框；`visual_engine.js` 質感拋光 | `/admin` 管理後台與 `/consult` 視覺播放 | API 純向後相容新增欄位；前端新增段嚴守零 `innerHTML` 與零 inline `<script>` |

### C2. `tests/test_run_nightly_batch_cli.py` 處理方式
- 因 `scripts/run_nightly_batch.py` CLI 預設改為 `enable_visual_autodraft=True`，`tests/test_run_nightly_batch_cli.py` 中既有多處以預設參數呼叫 `cli_main` 且僅測 FAQ／健康檢查／早退流程的案例，須在測試參數顯式補上 `--disable-visual-autodraft`（保持原測試意圖不變），並另行新增一條測試專門驗證「不帶旗標時 CLI 預設 `enable_visual_autodraft=True`、帶 `--disable-visual-autodraft` 時為 `False`」。
