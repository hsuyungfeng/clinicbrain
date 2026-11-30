# BACKLOG：nhi/醫美衛教影片旁白更新（**使用者定案：不做**）

> **決議（2026-11-30）：不執行。** 使用者定案「全部入庫使用，不需配音與新字幕」——影片維持現狀。本文件僅保留當時的架構查證結果，供日後若政策改變時參考，並非待辦。
>
> 緣起：Phase 63（edu_json 入庫）時使用者本想「同時重算影片旁白」，但架構查證後發現不適合塞進入庫 phase；最終使用者決定影片不動。

## 架構發現（已查證，省得重查）
- `data/videos/<topic_key>_landscape.mp4` 共 215 支對應本次接地 topic；抽查 4 支 **全為單一 h264 視訊流、無音軌、無字幕軌**（silent，字幕燒進畫面幀）。
- 畫面上的「旁白字幕」來源是 **`clinic.db` `visual_assets.ir_json` 的 `scenes[].caption`**（3 幕），**不是 `edu_json`**；該 caption 是當初算繪時從「舊」旁白凍結的副本。
- 影片由 `src/visual/video_queue.render_asset_to_video`（經 `scripts/run_video_render_queue.py`）**讀 `ir_json` 全場景算繪**；此即 Phase 11「照藍圖重算 17/21 變差」的路徑。
- 本地**未確認**可用之中文 TTS（僅見 `src/visual/raea_pipeline.py`、`reel_script.py`；未見 piper/espeak/edge-tts）。Phase 56 raea reels 有口白能力但屬另一條（`data/videos/reels`）。

## 可選路線（供未來 phase 規劃取捨）
- **A. 加 TTS 旁白音軌**：`ffmpeg -c:v copy` 沿用既有畫面幀（位元不變、零視覺回退、不碰 ir_json），用新 `edu_json` 接地內容產中文 TTS 做新音軌 mux 進去。**前置**：先確認/部署可用中文 TTS（品質、授權、離線）。副作用：畫面字幕仍是舊的，與口白內容可能不完全一致。
- **B. 更新 `ir_json.scenes[].caption` + 重算**：畫面字幕變新。**代價**：動 `ir_json`（需解除「不改藍圖」紅線並簽核）＋ Phase 11 重算品質回退風險 → 必須樣本品質閘（原片 vs 新片逐幀/指標比對）、原片備份、分批放行。
- **C. 混合**：先 A（加口白，低風險快速見效），B 留待確認重算品質穩定後再做。

## 前置與紅線
- 真值唯讀不變（golden/blind/manifest SHA-256）；`clinic.db` 若改 `ir_json` 需另行授權與備份/rollback。
- 原片一律先備份 `data/videos/_backup_pre_<phase>/<ts>/`。
- 走 herdr：Claude 規劃、PlanCheck（agy 或 Hermes）、Tester（Hermes）；人工樣本品質閘。

## 依賴
- 可在 Phase 63 入庫完成後進行（新接地內容已在 `edu_json`，可作為新字幕/口白來源）。
