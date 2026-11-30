# 62-PLAN-draft：nhi 全量內容接地（~314 支 `nhi-*` 分批接地至 `_nhi_edu_candidates/`）

> 草案作者：agy｜日期：2026-11-30｜狀態：草案，供 Claude 定稿正式 `62-PLAN.md`
> 依據：`62-CONTEXT.md`、`62-PRECHECK.md`、Phase 61 Pilot 實測（10/10 PASS，~105s／支）
> 專案：`./clinicbrain`｜工作目錄：`cd /home/hsuyungfeng/DevSoft/clinicbrain`

---

## 1. 範圍與目標

- **母體定義**：`clinic.db` `visual_assets` 中所有 `topic_key LIKE 'nhi-%'`（共 **314 筆**；明確排除 `nhi200_v2_manifest.json` 內的 88 筆醫美／外科療程）。
- **已完項目沿用**：Phase 61 Pilot 已完成的 **10 支**直接保留，透過 `--resume` 跳過，本 phase 處理其餘 **304 支**（預估 ~175–200 支具權威來源可接地，其餘標 `no_source`／`no_source_tcm` 記錄略過）。
- **產出位置**：候選寫入 `data/icd10/_nhi_edu_candidates/<topic_key>.json`（`status="candidate"`, `applied=false`），**不寫入 `clinic.db`、不自動入庫、不重算影片**。

---

## 2. 任務拆解

### T1：建構全量 URL 對照表（`62-URL-MAP.json`）
- 掃描 `visual_assets` 314 筆 `nhi-*` 與兩份 manifest 的 `icd10` / `disease_name`。
- 利用單次讀取之 NHS `/conditions/` A-Z 索引（640 個 slug）自動匹配＋規則對應 `www.nhs.uk/conditions/<slug>/`，並補齊已知穩定之 `health99` / `medlineplus` URL（若擴充 MedlinePlus 根路徑 `.html`，須先於 `source_allowlist.json` 明列或檢討前綴）。
- 中醫 50 支明確標記 `"source_url": null, "skip_reason": "no_source_tcm"`；查無合適頁面者標記 `"source_url": null, "skip_reason": "no_source"`。
- 產出 `.planning/phases/62-nhi-full-content-grounding/62-URL-MAP.json`（並由 Claude／使用者核對覆蓋清單）。

### T2：強化批次執行器（Checkpoint＋斷點續跑＋失敗隔離）
- 擴充 `scripts/ground_nhi_edu_pilot.py`（或新增 `scripts/run_nhi_edu_grounding_batch.py`）：
  - 支援 `--url-map`、`--batch-size 40`、`--offset`、`--resume`、`--dry-run`。
  - 維護 `data/icd10/_nhi_edu_candidates/_checkpoint.json`，每筆完成即即時寫入狀態（`done` / `no_source` / `no_source_tcm` / `scrape_fail` / `safety_fail` / `llm_fail`）。
  - 嚴格遵守 `llm_lock` + `Crawl-delay` + `max_attempts=3`；單筆失敗記錄後繼續下一筆，不中斷整批。

### T3：分批執行全量接地（每批 40 支，非尖峰執行）
- 依 `62-URL-MAP.json` 中 `source_url != null` 且尚未完成的項目（約 175–200 支），分 **5 批（每批 40 支，每批約 70 分鐘）** 執行：
  - Batch 1（0..39）→ 確認成功率 ≥ 90% 且無 Firecrawl／LLM 異常後再續跑 Batch 2–5。
  - 若任一批次失敗率 > 20% 或遭遇 WAF／服務中斷，立即停下回報 Claude。

### T4：全量品質報告與預審清單產出
- 擴充唯讀品質報告腳本，產出 `.planning/phases/62-nhi-full-content-grounding/62-QUALITY-REPORT.md`（與 JSON）：
  - 總覽統計：314 筆總數、可接地成功數、各類略過數（`no_source_tcm`、`no_source`）、失敗數（`safety_fail`、`llm_fail`、`scrape_fail`）。
  - 接地率、安全 Gate 通過率（目標 100%）、與現有 `edu_json` 的可改善點摘要。
  - 提供使用者一次性預審用之分組／分頁索引（供後續入庫 phase 使用）。

### T5：全 Mock 單元測試
- 新增／擴充測試：URL map 解析與 `no_source_tcm` 略過、checkpoint 寫入與 `--resume` 跳過已完成項、單筆 `safety_fail`/`scrape_fail` 不中斷批次、正式 `clinic.db` 唯讀不變。

---

## 3. 紅線（同 `62-CONTEXT.md §6`）
- 正式 `clinic.db`、`rag.db` 全程唯讀；`golden/`、`blind/`、manifest 真值 SHA-256 前後不變。
- 不改 `edu_json` 本體、不改藍圖／scene、不重算影片、不自動入庫、不排程、不 push、不重啟服務。

---

## 4. 驗收條件
1. `62-URL-MAP.json` 完整涵蓋 314 支 `nhi-*`（含 Pilot 10 支），每筆標明來源 URL 或 `skip_reason`。
2. 所有 `source_url != null` 項目皆已完成處理，成功產出候選比例 **≥ 90%**（預估總候選數 ≥ 170 支），且通過臨床安全 Gate **100%**。
3. `_checkpoint.json` 與 `62-QUALITY-REPORT.md` 完整記錄每筆狀態與失敗原因，重跑 `--resume` 0 重複寫入。
4. 全 mock 單元測試通過；`clinic.db`、`golden/`、`nhi400_manifest.json`、`nhi200_v2_manifest.json` SHA-256 全數不變；未 push。
