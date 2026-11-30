# 63-PLANCHECK — PLANCHECK（代理 PlanChecker）

- **審查者**：Hermes（代理 PlanChecker；agy Gemini 額度鎖約 69h，使用者授權 Hermes 兼任）
- **審查性質**：**唯讀**。未改任何檔、未寫 DB、未入庫、未 push、未 commit。DB 以 `file:…?mode=ro` 開啟；所有佐證來自現狀點讀。
- **對計檔案**：`63-PLAN.md`（2026-11-30 最終版）、`63-CONTEXT.md`、`63-OWNER-PREREVIEW-215.md`
- **實測時間**：2026-11-30 ~17:5x CST ｜ **最終結論：✅ PASS（附討論項 D1/D2，皆非阻斷；T8/T10/T6 執行前需澄清）**

---

## 一、逐構面檢核表

| # | 構面 | 計畫要求 | 檢核結果 | 佐證 |
|---|------|----------|----------|------|
| 1 | **達標**（215 `edu_json` 寫回 + 可完整回復）| 僅寫 `edu_json`+`edu_updated_at`，整庫/逐支備份，rollback 可完整還原 | ✅ 通過 | 215 唯一且全部對應 `visual_assets`（見 §三）；`edu_json`/`edu_updated_at` 均為 nullable TEXT，寫入無型別/約束風險 |
| 2 | **紅線 A**：只改 215 列的 `edu_json`/`edu_updated_at`，不動 `content_version`/`review_status`/其他欄位與其他列 | 明確寫入欄位僅二欄；T6 #4 校驗其餘欄位不變 | ✅ 通過（D4 已移除 grounded_prereviewed）| schema 確認 `review_status` 帶 CHECK 約束，D4 不碰該欄 → 零約束風險 |
| 3 | **紅線 B**：`golden/`、`blind/`、兩份 manifest SHA-256 未變 | Phase 63 不寫入此區 | ✅ 通過（唯一注意 D2）| `golden/tree_blueprints_49.json`、`nhi400_manifest.json`、`nhi200_v2_manifest.json` 均存在；Phase 63 全程不觸及 |
| 4 | **紅線 C**：176 略過集與其他欄位不動 | T6 #1/#4「其餘列逐列 hash 不變」| ✅ 通過 | 399 列 − 215 目標 = 184 非目標列（含 176 略過集 + 8 其他列）全在 T6 保護範圍 |
| 5 | **紅線 D**：影片只換旁白、不動藍圖/`ir_json`/場景 | 重算前備份原片至 `_backup_pre_phase63`、T8 樣本閘、T10 校驗 `ir_json` 未改寫 | ⚠️ 通過但需 D1 澄清機制 | 215 支原片全部存在（見 §三）；`run_video_render_queue.py` **會 `SELECT ir_json` 再完整重渲場景**，與「只換旁白」目標相容性待澄清 |
| 6 | **依賴與關卡 T1–T11** | T4 mock 先於 T5；T8 樣本閘先於 T9；兩個人工關卡 T5/T9 | ✅ 通過 | 執行順序 T1→T2/T3→T4(mock)→[T5 寫入令]→T6→T7→T8[人工放行]→[T9 批次令]→T10→T11，依賴明確 |
| 7 | **T5 人工放行** | 使用者「寫入」令前不得執行 T5 | ✅ 通過 | 紅線第 5 條 + §4 明定「T5 前寫入令」 |
| 8 | **T7 前置測試** | T7 為重算接線＋原片備份＋樣本 5 支；T8 確認無視覺回退 | ⚠️ 通過但需 D1 | T8 已內建「樣本→確認→批次」防禦，惟機制相容性見 D1 |
| 9 | **備份** | 整庫複製（先 flush `-wal`）+ 逐支舊 `edu_json` 匯出 | ✅ 通過 | 兩備份目錄父目錄均 writable 可建（見 §三） |
| 10 | **交易** | T5 單一 transaction；整批失敗 rollback 該批 | ✅ 通過 | 單支失敗記錄續跑、整批失敗即 rollback 該批並停下回報 |
| 11 | **冪等 / --resume** | 目標已等於候選且 `applied==true` 跳過；`--resume` 續跑；非 `--allow-reingest` 不重複覆寫 | ✅ 通過 | 目前 215 `applied==true` 為 0（全部待入）；冪等邏輯完整 |

---

## 二、唯讀實測佐證（實際點讀，非推測）

- **DB 為正式可寫庫**：`clinic.db` 存在且 52,199,424 bytes；表 `visual_assets` schema 確認含 `edu_json TEXT`（nullable）、`edu_updated_at TEXT`（nullable）、`content_version INTEGER NOT NULL`、`review_status TEXT CHECK(IN('pending','approved','rejected'))`。
- **215 候選全部對應 visual_assets**：候選 topic json（排除 `_checkpoint.json`）= **215**；`topic_key` 於 `visual_assets` **無重複**（399 列全唯一）；215 候選 **0 缺**、**0 多行**（`UPDATE WHERE topic_key IN(...)` 確切命中 215 列，無命中多列風險）。
- **T1 前置驗證 215/215 全過**：`status=="candidate"` 215｜`safety.passed==True` 215｜`edu_json` 存在可解析 215｜`edu_json.topic_key==topic_key` 215｜`applied==true` 已為 0（全待入庫）。
- **群 B 原片齊全**：`data/videos/<topic_key>_landscape.mp4` 對 215 候選 **215/215 全存在**（0 缺），重算來源無虞。
- **備份目錄可建**：`data/icd10/_nhi_edu_ingest_backup/` 父 writable、不存在（可建）；`data/videos/_backup_pre_phase63/` 父 writable、不存在（可建）。
- **真值區存在**：`golden/tree_blueprints_49.json`、`nhi400_manifest.json`、`nhi200_v2_manifest.json` 均存在；`blind/` 標註檔目前**不存在**（D2）。
- **重算包裝行為**：`scripts/run_video_render_queue.py`（161 行）第 68/75 行 `SELECT topic_key,title,ir_json FROM visual_assets` → `render_asset_to_video`，即**讀 ir_json 後完整重渲場景**；`rerender_nhi_narration.py` 尚未建立（T1 實作時新增）。

---

## 三、阻斷項 B#

**無（None）。** 所有已識別風險均有既有防禦（T4 mock、T5 入庫令、T8 樣本閘、T10 校驗、整庫/逐支備份、rollback）。未發現會導致資料遺失或違反紅線且未被吸收的阻斷。

---

## 四、討論項 D#（執行前澄清，非阻斷）

- **D1（優先）：群 B「只換旁白」目標與「薄包裝既有重渲器」機制的相容性。**
  既有 `run_video_render_queue.py` 讀取 `ir_json` 並完整重渲場景——此即 Phase 11「照藍圖重算變差」的回退來源。若 `rerender_nhi_narration.py` 只是薄包裝這些重渲器，會**重新渲染全場景**（非僅換旁白），可能重現 Phase 11 回退，與 D1 設計初衷相悖。
  建議：(a) 明確 wrapper 應是「**對既有幀重灌 TTS 音軌＋字幕**」的 re-dubbing 管線，而非從 `ir_json` 重渲；(b) 實作後、批次前，T8 樣本閘以**原片 vs 新片做逐幀/指標比對**（非僅肉眼），確認無視覺回退後才批次（T10 #5 已內建此防禦）。T8/T10 已吸收此風險，故設為 D 而非 B。

- **D2：T6 校驗 blind SHA-256 在 `blind/` 標註檔目前不存在時的容錯。**
  計畫 T6 #3 校驗「`blind/` … SHA-256 全未變」；現況 `golden/blind_labeling_sheet.xlsx`、`golden/blind_predictions.csv` **不存在**。因 Phase 63 全程不寫入 blind 區，SHA 自然不變、無資料風險；但 T6 腳本須對「檔案缺失」做容錯（跳過或斷言 absent），**避免 `sha256(open(path))` 崩潰而中斷 T6**。建議實作 T6 時補此 guard。

- **D3（次要）：整庫複製的一致性與 WAL。**
  計畫「先 flush `-wal` 再整庫複製」。若 DB 非 WAL 模式則 `-wal` flush 無效但無害；需確保複製期間無其他寫入行程（單進程維護環境，風險低）。rollback 亦提供整庫還原，風險已吸收。

- **D4（次要）：`content_version` 不增量之下游影響。**
  D4 不更動 `content_version`；範圍內消費者（群 B 重算讀 `edu_json.animation_hints`）直接讀 `edu_json`，不受影響。若日後有其他系統靠 `content_version` 增量感知重建，則需另行處理——目前不在範圍。

---

## 五、最終結論

**✅ PASS（附條件：執行前依 D1 澄清群 B 重算機制、依 D2 補 T6 blind 容錯）。**

計畫目標明確、紅線完整、依賴與兩個人工關卡（T5 入庫令 / T9 批次令）清楚、備份＋交易＋冪等＋`--resume` 足以防資料遺失；唯讀實測證實 215 候選全部對應、唯一無多行風險、原片齊全、備份可建、`edu_json` 可寫入無型別/約束風險。三項變更（A 新增群 B、B 移除退回安全網、C D4 只寫二欄）皆合理：D2 安全網移除有 OWNER-PREREVIEW-215（215 全採用）與 215/215 safety.passed 佐證；D4 只寫二欄避開 `review_status` CHECK 約束、縮小爆炸半徑。唯一需執行前澄清者為群 B 機制相容性（D1），已由 T8/T10 防禦吸收，不設為阻斷。

> 審查全程唯讀：未改程式、未改候選、未改真值、未寫 DB、未入庫、未 push。
