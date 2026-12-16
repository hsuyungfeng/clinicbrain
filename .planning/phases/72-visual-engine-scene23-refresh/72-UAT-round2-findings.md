# Phase 72 第二輪核對發現（Claude，2026-12-16）

## F1 疾病草稿 100% 失敗（阻斷）
用 worktree `6ed2e5a` 搭配副本 DB 對 tree 64、75、73 執行 `autodraft_from_tree`，**三支全部回傳 `param_error`**。
- 模型輸出符合新規則（以 tree 73 足癬為例）：
  - S2 `right.points`=["穿透氣鞋襪勤換襪","不共用拖鞋與毛巾","依指示完成藥物療程"]，`icons`=["breathable_wear","wash_hands","ointment"]
  - S3 `red_flags`=["大範圍紅腫請就醫","滲液化膿盡速回診","疼痛加劇應就診"]，`stage_notes` 共 3 句
- `shape_scene2_contrast_params` 與 `shape_scene3_timeline_params` 都成功，但 `blueprints.validate_params("contrast", …)` 與 `validate_params("timeline", …)` **都回傳 `(False, 'param_error')`**：規格沒有接受新的選填參數。
- 單元測試只測各別 shaper，沒有走 `parse_and_build_tree_ir` 加 `validate_params` 的完整路徑，所以沒有抓到。

## F2 截圖仍空白
`screens/*.png` 共 20 張，md5 都是 `e20a83c0…`。建議改用影片渲染：`render_asset_to_video(conn, topic_key, output_dir=…, force=True)` 產生 mp4，再用 `ffmpeg -ss <秒> -i x.mp4 -frames:v 1` 取第 6、14、22 秒的畫面，這條路徑已驗證可行。

## F3 與計畫不符
- 計畫寫「12 個內建 SVG 圖示」，實作用的是 emoji（💧👕✋…）。無頭 Chromium 可能缺字型而顯示為方框，各平台外觀也不一致。
- `nerve_pathway` 只有一個圓頭、一個圓角矩形身體、一條短曲線和一個紅框，**沒有畫出皮節帶狀分布**，品質遠低於既有版型。
- `drawNervePathway` 在 `visual_engine.js` 重複定義兩份。
