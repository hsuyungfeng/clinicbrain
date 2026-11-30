# 63-PLAN：nhi/醫美衛教接地候選入庫（寫回 `edu_json`，可備份、可回復）

> 作者：Claude（Planner）｜日期：2026-11-30｜狀態：Hermes PLANCHECK=PASS；群 A 已實作、Hermes Tester UAT 進行中
> 依據：`63-CONTEXT.md`、`63-OWNER-PREREVIEW-215.md`、Phase 62（215 支三方驗收 PASS）
> 專案：`./clinicbrain`｜工作目錄 `cd /home/hsuyungfeng/DevSoft/clinicbrain`
> 使用者決策：①授權就地寫入(先備份) ②215 支全入庫 ③預審完成後執行 ｜ D1=影片另開專屬 phase（群 B 移出，見 §5）D2=移除退回安全網 D3=負責人整批簽核+寫入令 D4=只更新 edu_json/edu_updated_at

## 0. 範圍
把 215 支接地候選的 `edu_json` 寫回 `clinic.db` `visual_assets`（Track A nhi 182 + Track B 醫美 33）。176 略過集不在本 phase。**影片不在本 phase**（見 §5：架構發現後改另立專屬 phase）。預審已完成（215 全採用），正式寫入仍待使用者「寫入」令。

## 1. 任務拆解（群 A — edu_json 入庫）
- **T1 入庫腳本** `scripts/ingest_nhi_edu_candidates.py`：參數 `--candidates-dir`、`--db`、`--backup-dir`、`--dry-run`、`--resume`、`--topics`、`--allow-reingest`。前置驗證（`status=="candidate"`、`safety.passed`、`topic_key` 在 `visual_assets`、`edu_json` 可解析且 `edu_json.topic_key==topic_key`，不符跳過不中斷）。**寫入欄位僅 `edu_json`（canonical dump, ensure_ascii=False）＋ `edu_updated_at`（D4）**；不動 `content_version`/`review_status`/其他欄位。冪等＋`--resume`；寫後標候選 `applied=true`+`applied_at`+`db_sha_before/after`。
- **T2 備份與回復** `scripts/rollback_nhi_edu_ingest.py`：寫前整庫複製 `clinic.db.bak`（先 flush `-wal`）+ 逐支舊 `edu_json` 匯出 `old_edu/<topic>.json`。rollback 預設逐列還原（亦提供 `--mode full --confirm-full` 整庫還原）。
- **T3 乾跑 Diff** `--dry-run`：不寫 DB、不備份，產 `63-INGEST-DRYRUN.md`（+JSON）逐支差異與入庫/跳過統計。
- **T4 入庫 mock 測試** `tests/test_nhi_edu_ingest.py`：臨時 sqlite—前置驗證擋壞候選、只改 edu 兩欄且其他欄/列不動、備份+逐列/整庫 rollback 還原、冪等/`--resume` 不重複、`--dry-run` 零寫入、全程 tmp 不碰正式 `clinic.db`。
- **T5 正式入庫**（**使用者「寫入」令後**）：`--backup` 後單一 transaction 寫 215 列；整批任一列命中數≠1 即 rollback 並停下回報；完成跑 T6。
- **T6 入庫後校驗** `scripts/verify_nhi_edu_ingest.py`（唯讀）：① 列數不變、恰 215 列 `edu_json` 變、其餘列逐列不變；② 入庫 `edu_json` 與候選 canonical 逐字相同；③ golden/兩 manifest SHA-256 未變（blind/ 缺檔容錯）；④ 其他欄位（含 `content_version`/`review_status`/`ir_json`）未變、176 略過集未動（以 `clinic.db.bak` before 比對）；⑤ 候選 `applied==true` 數==入庫數。
- **T7 報告** `63-SUMMARY.md`：入庫數/備份路徑/回復指令/校驗結果；更新 HANDOFF。

## 2. 紅線（不可違反）
- 僅寫 215 列的 `edu_json`/`edu_updated_at`；不動 `content_version`/`review_status`/其他欄位、不動其餘列與 176 略過集。
- **不改 `ir_json`/藍圖/scene、不重算影片**（本 phase 完全不碰 `data/videos/`）。
- `golden/`/`blind/`/兩份 manifest SHA-256 前後不變（唯讀真值）。
- 寫入前必備份（整庫 + 逐支舊 edu）；提供可用 rollback。不排程、不重啟服務、不 push、不 commit（除非使用者指示）。
- **使用者「寫入」令前不得執行 T5**（T1–T4 可先做，已完成）。
- 遇計畫外變更或整批失敗先 rollback 該批並回報 Claude。

## 3. 驗收條件
1. `63-INGEST-DRYRUN.md` 逐支列出將入庫/跳過與差異。（已產：215 入庫/0 跳過）
2. DB 備份存在、`rollback` 可完整還原（逐列 + 整庫）。
3. 入庫後 T6 全綠：恰 215 列 `edu_json` 變、其餘列與欄位不變、候選與 DB 逐字相同、真值 SHA-256 不變、`ir_json` 未變、176 略過集未動。
4. 候選 `applied=true` 數==入庫數；`--resume` 冪等 0 重複。
5. T4 mock 測試通過（已：7 passed）；正式 `clinic.db` 未被測試觸及。
6. `63-SUMMARY.md` 含統計、備份路徑與回復指令；未 push、未 commit（除非指示）。

## 4. 執行順序與關卡
T1→T2/T3（並行）→**T4 mock（已通過）**→**（使用者「寫入」令）**→T5 入庫→T6 校驗→T7 報告。
**人工關卡**：T5 前（入庫寫入令）。

## 5. 設計點（使用者已定案）
- **D1 → 影片另開專屬 phase（群 B 移出 Phase 63）**：架構查證發現 215 支影片**無聲、字幕燒進畫面且來源為 `ir_json.scene.caption`（非 `edu_json`）**，本地無確認可用之中文 TTS。要讓影片顯示新內容必須改 `ir_json`+重算（踩紅線＋Phase 11 回退風險），不適合本 phase。改另立專屬 phase 處理（見 `.planning/BACKLOG-video-narration.md`）。本 phase 恢復「不重算影片」紅線。
- **D2 → 移除退回安全網**：215 全採用，入庫腳本不含 reject 關卡。
- **D3 → 負責人整批簽核 + 寫入令**：核准依據 `63-OWNER-PREREVIEW-215.md`；T5 以使用者指令觸發。
- **D4 → 只更新 `edu_json`/`edu_updated_at`**：不動 `content_version`/`review_status`。

> 狀態：群 A 已由 Claude 實作完成並自驗（mock 7 passed、乾跑真實 215→215/0、clinic.db 未動）。Hermes Tester UAT 進行中（複本實跑真實寫入路徑+rollback，正式庫全程不碰）。UAT PASS + 使用者「寫入」令後執行 T5。Claude 不自行標 PASS。
