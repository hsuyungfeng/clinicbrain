# 63-CONTEXT：nhi/醫美衛教接地候選入庫（寫回 edu_json）

> 作者：Claude（Planner）｜日期：2026-11-30｜專案：`./clinicbrain`（`cd /home/hsuyungfeng/DevSoft/clinicbrain`）
> 前置：Phase 61 Pilot（10 支）、Phase 62 全量（215 支，三方驗收 6/6 PASS）

## 1. 目標
把 Phase 61/62 產生、通過安全閘的 **215 支接地候選**（`data/icd10/_nhi_edu_candidates/<topic>.json`）**寫回 `clinic.db` 的 `visual_assets.edu_json`**，使線上衛教文字/旁白採用 NHS 權威接地版本。

## 2. 使用者已拍板決策（2026-11-30）
- **D-授權**：**授權就地寫入**正式 `clinic.db`；但**必須先備份**（時間戳 clinic.db 副本）＋**保留被覆寫的舊 `edu_json`**（可一鍵回復）。
- **D-範圍**：**215 支全入庫**（safety 已 100% 通過即入庫；預審為批次一次性簽核，不作逐支過濾）。176 支略過集已另簽核維持現狀，**不在本 phase**。
- **D-時機**：**預審完成後再執行**。本 phase 現在只寫計畫 + agy PLANCHECK；待 215 支診所預審完成、負責人下令後才執行入庫。

## 3. 本 phase 的紅線調整（重要）
- 本 phase 是整條接地鏈**唯一獲授權寫 `clinic.db`** 的一步，且**僅限 215 支目標列的 `edu_json`（及 `edu_updated_at`）欄位**。
- **仍為唯讀、SHA-256 不得變**：`data/visual/golden/`、`blind/`、`nhi400_manifest.json`、`nhi200_v2_manifest.json`。
- `visual_assets` 其餘 214 列（176 略過集 + 其他）與所有其他欄位（`ir_json`/藍圖/`title`/…）**不得更動**。
- **不重算影片**、不改藍圖/scene、不排程、不重啟服務、不 push、不 commit（除非使用者指示）。

## 4. 既有可用資產（已查核）
- `visual_assets` 欄位含 `edu_json`、`edu_updated_at`、`content_version`、`review_status`、`source_type`。
- 215 候選 `topic_key` **全部對應** `visual_assets` 既有列（0 缺）。
- 候選 JSON 結構：`{topic_key, icd10_code, status:"candidate", applied:false, provenance{…}, safety{passed,status,violations,gate_type}, source_markdown_excerpt, edu_json{…}}`。

## 5. 設計點（使用者已定案 2026-11-30）
- **D1 → 影片另開專屬 phase（群 B 移出）**：架構查證發現 215 支影片無聲、字幕燒進畫面且來源為 `ir_json.scene.caption`（非 `edu_json`），本地無確認可用中文 TTS。要讓影片顯示新內容須改 `ir_json`+重算（踩紅線＋Phase 11 回退風險），不適合本 phase。改另立專屬 phase（`.planning/BACKLOG-video-narration.md`）。本 phase 恢復「不重算影片、不改 ir_json」紅線。
- **D2 → 移除退回安全網**：215 全採用、無退回，入庫腳本不含 reject 關卡。
- **D3 → 負責人整批簽核 + 寫入令**：核准依據 `63-OWNER-PREREVIEW-215.md`；T5/T9 以使用者指令觸發；雲端逐支 verdict 不必要。
- **D4 → 只更新 `edu_json`/`edu_updated_at`**：不動 `content_version`/`review_status`。

> 註：D1 經架構查證後回歸「本 phase 不碰影片」，維持「不重算影片、不改 ir_json」紅線；影片旁白另立專屬 phase。
