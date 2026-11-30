# 63-SUMMARY — Phase 63 群 A（edu_json 入庫）執行摘要

- **工作目錄**：`/home/hsuyungfeng/DevSoft/clinicbrain`
- **日期**：2026-11-30
- **狀態**：**群 A 完成並上線**（215 支 edu_json 已入庫使用；經一次「入庫→校驗→整庫回復→再入庫」完整來回驗證）。**群 B（影片）使用者定案不做**：影片維持現狀、不配音、不改字幕。
- **角色**：Claude=Planner+Executor（agy Gemini 額度鎖 ~69h，使用者授權）；Hermes=PlanChecker+Tester（本地 Ornith 35B）。

## 1. 成果
- **入庫 215 支**（Track A nhi 182 + Track B 醫美 33）、跳過 0。每支 `edu_json` 以 NHS 接地候選覆寫，`edu_updated_at` 更新為入庫時間。
- **僅寫兩欄**（D4）：`edu_json`、`edu_updated_at`；`content_version`/`review_status`/`ir_json`/其他欄位**未動**。
- clinic.db sha256：`613bec0b…f6524c`（入庫前基準）→ `cee5f70c…`（最終上線）。候選已標 `applied=true`+`applied_at`+`db_sha_before/after`。

## 2. 備份與回復
- 整庫備份：`data/icd10/_nhi_edu_ingest_backup/20261130T155600Z/clinic.db.bak`（+ `old_edu/<topic>.json` 215 支舊 edu + `backup_manifest.json`）。
- 回復指令（逐列）：
  `python scripts/rollback_nhi_edu_ingest.py --backup-dir data/icd10/_nhi_edu_ingest_backup/20261130T155600Z`
  整庫還原：加 `--mode full --confirm-full`。

## 3. 校驗（T6，對照備份 before）→ 全數 PASS
- ② 215/215 入庫 edu_json 與候選 canonical 逐字相同；⑤ 候選 applied==true 215/215。
- ③ golden/nhi400_manifest/nhi200_v2_manifest SHA-256 全未變；blind/ 缺檔容錯。
- ① 列數 399→399 不變；恰 215 列 edu 變；④ 184 非目標列完全未變、目標列僅 edu 欄變（content_version/review_status/ir_json 未動）、176 略過集未動。

## 4. 驗收（Hermes Tester UAT，複本實跑）→ 全數 PASS
- `63-UAT-groupA.md`：pytest 7/7、乾跑 215/0、複本實跑入庫+verify 全綠、rollback 邏輯逐表比對一致、正式 clinic.db sha256 全程未變（UAT 階段）。

## 5. 交付物
- 腳本：`scripts/ingest_nhi_edu_candidates.py`、`scripts/rollback_nhi_edu_ingest.py`、`scripts/verify_nhi_edu_ingest.py`
- 測試：`tests/test_nhi_edu_ingest.py`（7 passed）
- 報告：`63-INGEST-DRYRUN.md`、本摘要、`63-PLANCHECK.md`、`63-UAT-groupA.md`

## 6. 紅線遵守
- 僅改 215 列 edu_json/edu_updated_at；golden/blind/manifest 真值 SHA-256 未變；ir_json/藍圖未動、影片未碰；176 略過集未動。
- **未 commit、未 push**（clinic.db 為本機未提交變更）。如需保存版本另行 commit。

## 7. 後續
- **影片旁白：使用者定案不做**（影片維持現狀、不配音、不改字幕）。`.planning/BACKLOG-video-narration.md` 標為不執行，僅保留架構發現供日後若有需要參考。
- clinic.db 已為最終上線狀態（215 接地 edu_json 生效）；如需回復用 §2 指令。
- 未 commit、未 push（clinic.db 為本機未提交變更）。
