# Phase 73 PLANCHECK

日期：2026-12-16
審查對象：`.planning/phases/73-visual-engine-browser-test-gap/73-PLAN.md`（repo `/home/hsuyungfeng/DevSoft/clinicbrain`，branch `main`，HEAD `b74490a`）
結論：**PASS**

## 阻斷項（B#）

- 無（0 項）。

## 討論項（D#）

- **D1（T2 / T3 幾何元素定位方式）**：`visual_engine.js` 的警訊卡矩形、里程碑節點與 `nerve_pathway` 紅框未額外掛 `data-*` 屬性，建議在測試的 `page.evaluate(...)` 中以「目標 `text` 元素的 `getBoundingClientRect()` 落在某個 `rect` 包圍盒內」反查對應的 `rect`（例如包圍 `red_flags` 第一項的 `rect` 即為警訊卡矩形，包圍 `region_label`/`lesion_label` 的 `rect` 即為紅框），即可穩定取得 `y1`/`y2` 而不依賴脆弱的 DOM 索引。

## 重點核查結果

1. **T1 第 3 點（排除字幕與頁碼徽章）**：**可行**。實查 `src/web/static/visual_engine.js:4571-4605`，字幕底框、左側頁碼膠囊矩形、頁碼文字 `(segIdx + 1) + "/" + count` 以及字幕文字皆固定帶有 `"data-subtitle": "1"` 屬性，可直接以 `el.getAttribute("data-subtitle") === "1"` 排除，無須硬編碼文字內容。
2. **T2 第 2 點與 T3 第 2 點（`getBoundingClientRect` 穩定取得）**：**可行**。字幕框可直接選取 `rect[data-subtitle="1"]`（寬度 > 500 的底框）；警訊卡矩形、里程碑節點與 `nerve_pathway` 紅框可透過目標 `text` 的 `getBoundingClientRect()` 與相鄰/包圍 `rect`/`circle` 的幾何關係穩定定位。
3. **T4（現況測試與既有測試衝突性）**：**無衝突**。計畫限定只新增單一新檔 `tests/test_visual_engine_phase72_browser.py`，不修改 `src/` 與任何既有測試檔，僅記錄 `timeline` 誤用 `steps` 時靜默落回預設的現況。
