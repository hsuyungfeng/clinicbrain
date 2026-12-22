# Phase 72 PRECHECK（唯讀實測，2026-12-16）

**結論：PASS**

## 1. 瀏覽器測試與 Playwright 實測
- 前置行程檢查：`pgrep -af 'playwright|chrom|ffmpeg'` 確認無其他 `clinicbrain` Playwright 測試或 `ffmpeg` 影片渲染行程。
- `.venv/bin/python -c "import playwright; print('playwright: OK')"` → **`playwright: OK`**。
- 單獨執行 `.venv/bin/python -m pytest tests/test_visual_engine_browser.py -q -p no:cacheprovider`：
  - 結果：**`19 passed in 22.26s`**（Playwright + Chromium 可於本機正常執行）。

## 2. 副本 DB 建立方式與 `visual_assets` 現況
- 正式 `clinic.db`（`mode=ro` 唯讀）：`visual_assets` 共 **402 筆**，欄位含 `metadata`（`['id', 'clinic_id', 'topic_key', 'title', 'keywords', 'ir_json', 'source_type', 'review_status', 'reviewed_at', 'content_version', 'metadata', 'created_at', 'updated_at', 'template_override', 'edu_json', 'edu_updated_at']`）。
- 副本 DB 建立方式：單元測試使用 `tmp_path`；實際渲染測試使用 `cp clinic.db /tmp/clinic_p72_copy.db`（或 `sqlite3.backup`）隔離，不觸及正式 `clinic.db`。

## 3. Port 與服務衝突（對照 `notes/local-ports.md`）
- `ss -tlnp | grep -E ':(8002|8012|8000|8080)\b'`：
  - `8000`、`8002`（`hermes-api`）、`8080`（Local LLM）皆已佔用。
  - 若需啟動副本 API 服務進行前端驗收，應使用未佔用埠（如 `8012`）並指定副本 DB，**不得動用 `8000` 或 `8002`**。

## 4. 快取鹽與影片渲染耗時
- `src/visual/video_queue.py:50` `_visual_engine_salt()` 以 `visual_engine.js` SHA-256 前 12 碼為鹽；引擎任何修改皆會使現有 402 筆快取失效並排入重渲染。
- 依計畫第 4 節估算，每支影片約 2 分鐘，每晚 30 支約 60 分鐘（未在本 PRECHECK 實際啟動 `ffmpeg` 渲染，避免與瀏覽器測試併發）。
