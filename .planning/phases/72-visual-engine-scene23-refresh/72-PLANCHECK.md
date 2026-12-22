# Phase 72 PLANCHECK（agy，2026-12-16）

**結論：PASS**（阻斷項 0 項；討論項 D1–D5）

## 特別檢查核對（唯讀）
1. **舊 IR 相容性**：T1（`right.points` / `icons`）與 T2（`red_flags` / `stage_notes`）皆設計為選填參數，未帶新參數時走既有繪製分支；第 3 節明列「舊 IR 相容（不帶新參數的 IR 輸出不變）」單元測試 ✔。
2. **約 400 張卡片影響與抽樣比對**：`visual_assets` 實測 402 筆；第 4 節已明定合併前跑完瀏覽器測試，並抽樣截圖 5 種常見版型與修改前比對 ✔。
3. **`metadata` 存駁回原因是否足夠**：`visual_assets` 已具 `metadata` 欄位（PRECHECK 已確認），以 `review_reasons` JSON 陣列儲存不需改 schema，足夠支撐單筆／批次駁回與 `autodraft` 自癒回饋 ✔。
4. **`nerve_pathway` 範圍是否過大**：T4 採單一參數化版型（`nerve` 列舉 4 種），範圍可控；且明確規定修改 `primary_care_36_catalog.json` 前須徵求使用者同意 ✔。
5. **Hermes 測試步驟**：第 3 節已明確規定「瀏覽器測試不要和影片渲染或其他瀏覽器測試同時執行」，且 Hermes 只跑測試不改程式、不做驗收，可行 ✔。

## 阻斷項
- 無。

## 討論項（非阻斷）
- **D1（T4 目錄修改同意）**：若 36 病目錄中帶狀皰疹要改用 `nerve_pathway`，須先徵求使用者同意後才改 `primary_care_36_catalog.json`。
- **D2（T6 `video_render_limit` 暫調與 GPU 負載）**：`prefect.yaml` 暫調為 30 與重新部署須經使用者同意，且執行期間須觀察 MI50 溫度。
- **D3（決策 b：草稿渲染前先核准）**：與計畫整體審核閘門一致，執行時須維持「未核准不發布」。
- **D4（副本 API Port）**：若 T5 前端需要啟動副本服務實測，須避開已佔用的 `8000`/`8002`/`8080`，改用如 `8012`。
- **D5（Hermes 串行執行）**：派工 Hermes 跑第 3 節測試時，務必明確要求**串行**執行瀏覽器測試，嚴禁與 `ffmpeg` 影片渲染或多個 Playwright 行程同時跑。
