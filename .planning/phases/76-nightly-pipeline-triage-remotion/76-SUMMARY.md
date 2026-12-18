# Phase 76 完工摘要（Workstreams 76A–76D）

日期：2026-12-18　執行：Executor (`agy`)

## 1. 完成項目
- **76A（夜間全自動管路＋統一 Qwen4）**：
  - `src/batch/runner.py`：`BatchConfig` 維持 `enable_visual_autodraft=False`、`skip_video_render=True`、`max_visual_autodraft=5`，新增 `visual_reserved_seconds=600.0`；`BatchContext` 新增 `llm_budget_exhausted()` 與 `pre_visual_budget_reached`；`BatchStage` 新增 `always_run=False` 並將 `video_render` 設為 `always_run=True`；`_BATCH_STAGES` 將 `gap_check` 前置至 `plan_faq` 之前。
  - `src/pageindex/llm_client.py`：新增 `get_active_model_id(base_url=None) -> Optional[str]`（重用 `/v1/models` TTL 快取）。
  - `src/visual/reel_script.py`：移除 `"Ornith-1.5-35B"` 硬編碼，改呼叫 `get_active_model_id()`，離線或查無模型時自動降級 `source="fallback"`。
  - `scripts/run_nightly_batch.py`：CLI 預設開啟 `enable_visual_autodraft=True`（附 `--disable-visual-autodraft`、保留 `--enable-visual-autodraft` 相容 no-op），新增 `--enable-video-render`。
  - `tests/test_run_nightly_batch_cli.py`（依 C2）：既有案例補上 `--disable-visual-autodraft`，並新增預設與旗標切換測試；新增 `tests/test_phase76_nightly_pipeline.py`。
- **76B（`pending` 綠黃分流與管理介面）**：
  - 新增 `src/visual/triage.py`：`classify_visual_triage`（引用 `ALIGNMENT_THRESHOLD=0.85`、`validate_ir`、`score_visual_ir_alignment`、`validate_visual_text`）與 `classify_faq_triage`（固定 `validate_single_faq(..., check_dosage=True, require_doctor_warning=True)` 與 `is_answer_thin`）。
  - 更新 `src/api/routes/admin/visuals.py` 與 `src/api/routes/admin/faq_review.py`：支援 `triage=all|green|yellow` 篩選與 `triage_counts` 回傳。
  - 更新 `src/web/static/app.js`：新增 `renderTriageBar`（純 DOM API，零 `innerHTML`），提供「🟢 滿分無違規（N）」／「🟡 需醫師重點看過（M）」篩選與「🟢 一鍵批次核准目前綠燈項」（含總筆數＋主題摘要確認對話框）。
  - 新增 `tests/test_phase76_pending_triage.py`。
- **76C（動畫質感雙軌升級）**：
  - `src/web/static/visual_engine.js`：新增 `easeOutExpo`、`easeInOutCubic` 與 `subtitleSafeY`。
  - 新增獨立 `video_remotion/` 30fps Remotion 模板骨架（`package.json`、`.gitignore`、`src/Root.tsx`、`src/ClinicExplainer.tsx`；未安裝外部 npm 套件）。
  - `src/visual/video_queue.py`：預設維持 `legacy`，支援 `backend="remotion"` 並在缺 Node/依賴或 CLI 失敗時自動降級回 `legacy`。
- **76D（Qwen4 副本庫 5 題 A/B 實測）**：
  - 新增 `scripts/eval_phase76_qwen4_ab.py`，透過 `tempfile.TemporaryDirectory()` 與 `scripts/clinic_db_dump.py restore` 建立隔離副本庫進行抽測。

## 2. 紅線與驗證
- 嚴格遵守 Zero PHI 與不寫入正式庫 `clinic.db` 原則，未修改 `clinicbrain-nightly.service`，未重啟 8000 埠服務，未執行 `git commit` / `git push`。
