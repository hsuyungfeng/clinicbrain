# Phase 73 SUMMARY

日期：2026-12-16
執行者：agy
工作目錄：`/home/hsuyungfeng/DevSoft/clinicbrain`（branch `main`，HEAD `f8e600f`）

## 產出檔案

- 新增 `tests/test_visual_engine_phase72_browser.py`（未修改 `src/` 與任何既有測試檔）

## 任務執行明細

- **T1（commit `2399f5c`）**：`test_t1_contrast_points_icons_and_safe_zone`
  - 以 `contrast` 帶 `right.points`（3 項）、`right.icons`（3 個圖庫值）與 `left.icon` 於 `u = 0 / 0.5 / 1` 掛載並 `renderAt` 繪製，逐項比對 `textContent`、確認可見圖形元素存在，並以 `el.getAttribute("data-subtitle") === "1"` 排除字幕與頁碼後檢查安全區與零 `console` 錯誤。
- **T2（commit `73af396`）**：`test_t2_timeline_red_flags_above_timeline_and_stage_notes`
  - 以 `timeline` 帶 `milestones`、`red_flags`、`stage_notes` 繪製，逐項比對 `red_flags` 文字、以 `getBoundingClientRect()` 反查包圍 `red_flags[0]` 的警訊卡矩形確認 `cardY2 < milestoneY1`、確認當期 `stage_notes[2]` 位於頁首區（`y2 <= 130`），並通過安全區與零 `console` 錯誤檢查。
- **T3（commit `1ae7d18`）**：`test_t3_nerve_pathway_labels_and_no_subtitle_overlap`
  - 以 `nerve_pathway`（`dermatome_thoracic`）繪製，逐項比對 `origin_label`、`region_label`、`lesion_label` 與 `step_labels`，反查包圍 `region_label` 與 `lesion_label` 的紅框矩形確認 `boxY2 < subtitleY1`（不與 `rect[data-subtitle="1"]` 重疊），並通過安全區與零 `console` 錯誤檢查。
- **T4（commit `f8e600f`）**：`test_t4_timeline_misnamed_steps_silently_falls_back_to_default_current_behavior`
  - **現況測試（非期望行為）**：記錄 `timeline` 誤傳 `steps`（正確鍵名為 `milestones`）時不會報錯，引擎會靜默落回 `BLUEPRINTS["timeline"]["defaults"]["milestones"]` 的現況；未修改引擎行為。

## 驗收指令與輸出

### (1) 新檔單獨執行

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_visual_engine_phase72_browser.py
```

```text
....                                                                     [100%]
4 passed in 2.22s
```

### (2) 完整回歸

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_visual_*.py tests/test_harness_optimizer.py tests/test_admin_api.py tests/test_refresh_video_cache_salt.py
```

```text
=========================== short test summary info ============================
FAILED tests/test_visual_assets_real_ir.py::test_approved_only_100_percent_clean
1 failed, 289 passed, 4 warnings in 124.26s (0:02:04)
```
（僅餘允許的既有失敗 `test_approved_only_100_percent_clean`，其餘 289 項全數通過。）

## 第二輪

### T1 圖示斷言補強（commit `bfd5bab` on `main`）

- **原斷言為何是空的**：第一輪 `assert visible_icon_shapes >= len(icons)` 計算的是整張 SVG 內所有可見幾何圖形總數（不含背景與字幕）；在完全不帶 `points`/`icons` 時預設點陣就有約 38 個圖形，帶入 `points`+`icons` 反而因點陣被文字卡取代而降至 16 個，因此該門檻即使零圖示也會恆真通過。
- **修正內容**：於 `tests/test_visual_engine_phase72_browser.py` 的 `test_t1_contrast_points_icons_and_safe_zone` 改為逐一驗證三個 `icons`（`breathable_wear`、`wash_hands`、`ointment`）：
  1. SVG 內存在 `path` 其 `d` 屬性精確等於 `visual_engine.js` `iconPath` 對照表字串，且不等於 fallback `"M -5 0 L -1 4 L 6 -4"`。
  2. 該 `path` 可見（`opacity > 0.01`、`getBoundingClientRect` 寬高 > `0.1`），且中心點落在對應文字卡 `rect`（反查包圍 `points[i]` 文字的最小矩形）範圍內。
  3. 新增反向保護：以不帶 `icons` 的相同 IR 於 `u = 1.0` 繪製時，上述三個 `d` 值皆不應出現。

### 驗收指令與輸出

#### (1) 新檔單獨執行

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_visual_engine_phase72_browser.py
```

```text
....                                                                     [100%]
4 passed in 2.36s
```

#### (2) 完整回歸

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_visual_*.py tests/test_harness_optimizer.py tests/test_admin_api.py tests/test_refresh_video_cache_salt.py
```

```text
=========================== short test summary info ============================
FAILED tests/test_visual_assets_real_ir.py::test_approved_only_100_percent_clean
1 failed, 289 passed, 4 warnings in 123.61s (0:02:03)
```
（僅餘允許的既有失敗 `test_approved_only_100_percent_clean`，其餘 289 項全數通過。）
