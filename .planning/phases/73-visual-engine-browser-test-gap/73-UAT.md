# Phase 73 UAT（Claude，2026-12-16 18:56）

**對象**：`clinicbrain` branch `main`，HEAD `bfd5bab`（未 push）。
**結論：PASS。** Phase 72 遺留的瀏覽器測試缺口已補上，且經變異測試證實斷言非恆真。

## 一、Claude 獨立重跑（非引用 agy 數據）

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_visual_engine_phase72_browser.py
```
```text
4 passed in 2.33s
```

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_visual_*.py tests/test_harness_optimizer.py tests/test_admin_api.py tests/test_refresh_video_cache_salt.py
```
```text
FAILED tests/test_visual_assets_real_ir.py::test_approved_only_100_percent_clean
1 failed, 289 passed, 4 warnings in 124.95s (0:02:04)
```

僅餘允許的既有失敗，與 agy 回報一致（Phase 72 時為 285 passed，本 phase 新增 4 項）。

## 二、逐項核對

| 項目 | 結論 | 證據 |
|---|---|---|
| T1 文字卡：三項 `points` 文字實際出現 | **PASS** | 逐項比對 `textContent`，u=0/0.5/1 皆驗 |
| T1 圖示：三個 `icons` 存在、可見、與文字卡配對 | **PASS（第二輪修正後）** | 比對 `path` 的 `d` 是否精確等於 `iconPath` 對照表字串、排除 fallback、檢查可見性與中心落在對應卡片矩形內 |
| T2 警訊卡在時間軸之上 | **PASS** | 反查包圍 `red_flags[0]` 的最小矩形，斷言 `cardY2 < milestoneY1` |
| T2 `stage_notes` 於頁首區 | **PASS** | 當期 note 的 `y2 <= 130` |
| T3 `nerve_pathway` 四標籤與紅框不壓字幕 | **PASS** | 反查紅框，斷言 `boxY2 < subY1`（`rect[data-subtitle="1"]`）。此即 72-UAT 的瑕疵、`778516a` 的修正，現已有自動化測試守住 |
| T4 參數名稱錯誤靜默落回預設（現況紀錄） | **PASS** | 斷言誤傳的 `steps` 不出現、預設里程碑出現；SUMMARY 已標明為現況而非期望行為 |
| 安全區判定未硬編碼文字 | **PASS** | 一律以 `el.getAttribute("data-subtitle") === "1"` 排除字幕與頁碼；Claude 核實 `visual_engine.js` 內該屬性共 6 處 |
| 未改動 `src/` 與既有測試檔 | **PASS** | 本 phase 五個 commit 僅觸及 `tests/test_visual_engine_phase72_browser.py` 與 `.planning/` |

## 三、第一輪的空斷言（已於第二輪修正）

第一輪 T1 以 `assert visible_icon_shapes >= len(icons)` 判斷圖示存在，但該值統計整張 SVG 內所有可見幾何圖形。Claude 實測：

- 完全不帶 `points`／`icons`：可見圖形 **38** 個（遠高於門檻 3）
- 帶 `points`＋`icons`：**16** 個（點陣被文字卡取代而減少）

故零圖示時亦恆真通過，等於未驗到 PLAN T1 第 2 點。第二輪 `bfd5bab` 已改為精確比對。

## 四、變異測試（Claude 執行，驗證斷言非恆真）

| 變異 | 預期 | 實測 |
|---|---|---|
| 測試期望的 `ointment` `d` 改為 `water_cup` 的 `d`（引擎仍畫 `ointment`） | 應失敗 | **失敗**，`{'iconName': 'ointment', 'reason': 'missing_icon_path'}`，證實斷言確實比對實際 DOM |
| 測試自帶的反向保護：移除 `icons` 後重繪 | 三個 `d` 皆不應出現 | 通過（含於 4 passed 內） |

變異測試用的暫存檔已刪除，`git status` 無殘留。

## 五、未涵蓋範圍

- 既有失敗 `test_approved_only_100_percent_clean` 未處理（原即列為允許）。
- T4 所記錄的「未知參數靜默落回預設」是否要改為拒絕，屬引擎行為變更，未在本 phase 範圍，待使用者決定。
- 本 phase 未 push。
