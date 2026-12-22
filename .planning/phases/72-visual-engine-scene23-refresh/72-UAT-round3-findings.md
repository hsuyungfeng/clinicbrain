# Phase 72 第三輪核對發現（Claude，2026-12-16 17:05）

已確認改善：9 張場景截圖是真實畫面（md5 互不相同）；第二場景的文字卡加 SVG 圖示清楚可讀；tree 64、75、73 都能成功產生草稿。

## G1 警訊卡被其他圖層蓋住（阻斷）
看 `render_*_s3.png` 發現：
- 腸胃炎與癬：舊的三顆綠色圓圈（units／mature 效果）畫在紅色警訊卡**之上**，蓋住第一條警訊（例如「持續高燒不退」）。
- 帶狀皰疹（connectors=nerve_regeneration）：神經修復專科圖整張蓋在警訊卡上，**完全看不到任何警訊**。
- 修法方向：有 `red_flags` 時，警訊卡要畫在最上層（在 timeline 繪製的最後才畫），或在最後階段不畫 units／專科圖。要逐一驗證 `connectors` 的全部列舉值（none、nerve_regeneration、vessels、bone_healing 等），警訊文字都不能被遮住。

## G2 帶狀皰疹第一場景沒有套用 nerve_pathway（阻斷）
`primary_care_36_catalog.json` 的 `icd-b029-herpes-zoster` 被新增了頂層欄位 `scene1_blueprint`、`scene1_params`，但程式讀取的是 `ir.scenes[0]`（`autodraft._scene1_catalog()` 取 `e["ir"]["scenes"][0]`），而那裡仍是 `pathology_mechanism`／`skin_barrier`，所以 `render_b029_herpes_zoster_s1.png` 仍是皮膚分層圖。
- 修法：直接把 `ir.scenes[0]` 的 `blueprint` 改成 `nerve_pathway`、`params` 改成 nerve_pathway 參數，並**移除**新增的頂層欄位（不得新增目錄規格外的欄位）；跑 `src/visual/icd10_catalog.validate_catalog_entry` 確認 36 筆全部通過。
- 加一個測試：`infer_scene1_blueprint` 加上 `enforce_scene1` 對 `icd-b029-herpes-zoster` 回傳 `nerve_pathway`。

## G3 版型前後對照截圖仍為空白
`screens/before_*.png`、`after_*.png` 共 11 張，md5 仍是同一個空白值。計畫第 4 節要求抽樣 5 種常見版型做前後對照，這是判斷約 400 張卡片有沒有被改壞的依據。請用同樣的影片渲染加 ffmpeg 方法：挑 5 支**既有已核准**的資產（版型要不同），分別用 `8d41eea` 的引擎（改版前）與 `phase72-engine` 的引擎（改版後）在副本渲染，截取同一秒數的畫面並排比對。不帶新參數的舊 IR，畫面應該幾乎一樣。
