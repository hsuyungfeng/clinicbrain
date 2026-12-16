# Phase 73 PRECHECK

日期：2026-12-16
工作目錄：`/home/hsuyungfeng/DevSoft/clinicbrain`（branch `main`，HEAD `b74490a`）

## 1. `pgrep -af 'playwright|chrom|ffmpeg'` 現況

- 無任何 `ffmpeg` 或測試用 Playwright / Chromium 行程。
- 僅見系統開機常駐行程：
  - Firecrawl 相關：`chromedriver`（PID 4396）、`chrome-headless-shell`（PID 5286、5528、5555，父行程 `docker.sh` / `node dist/api.js`）。
  - 桌面瀏覽器：`/opt/google/chrome/chrome`（PID 10011 等）。

## 2. Playwright 與 Chromium 可用性實測

執行指令：
```bash
cd /home/hsuyungfeng/DevSoft/clinicbrain && /home/hsuyungfeng/DevSoft/clinicbrain/.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_visual_engine_browser.py
```

結果：
```text
...................                                                      [100%]
19 passed in 22.99s
```

`.venv` 內 Playwright 與 Chromium 可正常執行且全數通過（耗時 22.99s）。

## 3. `BLUEPRINTS` 與 Shaper 參數鍵名核實

- `nerve_pathway in blueprints.BLUEPRINTS`：`True`
- `shape_scene2_contrast_params` 輸出鍵名：
  - 頂層：`['left', 'right']`
  - `left`：`['title', 'note', 'mode', 'core_effect', 'core_label', 'footnote', 'unit_fill', 'icon']`
  - `right`：`['title', 'note', 'mode', 'rows', 'per_row', 'footnote', 'unit_fill', 'points', 'icons']`
- `shape_scene3_timeline_params` 輸出鍵名：
  - `['milestones', 'unit_effect', 'connectors', 'units', 'unit_fill', 'red_flags', 'stage_notes']`（確認時間軸鍵名為 `milestones`，而非 `steps`）
