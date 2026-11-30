# 62-PLAN：nhi 與醫美衛教全量內容接地（Track A + Track B）

> 作者：Claude（Planner）｜日期：2026-11-30｜狀態：待 agy PLANCHECK
> 依據：`62-CONTEXT.md`、`62-PRECHECK.md`、`62-PRECHECK-medispa.md`、Phase 61 Pilot（10/10 PASS，~105s/支）
> 專案：`./clinicbrain`｜工作目錄 `cd /home/hsuyungfeng/DevSoft/clinicbrain`
> 治理（使用者定）：一般醫學＝權威來源＋診所一次預審；**醫美＝權威/核定來源＋較嚴審核（涉醫療廣告法，不套一次預審）**。本 phase 只產候選，不入庫。

## 0. 範圍（使用者已拍板）

### Track A — nhi-*（visual_assets 共 314 支）
| 類別 | 支數 | 處理 |
| :--- | ---: | :--- |
| 西醫 `nhi-w*` | 232 | NHS `/conditions/`＋MedlinePlus 接地 |
| 牙科 `nhi-d*` | 31 | NHS 可對應者接地；細項標 `no_source` |
| 中醫 `nhi-c*` | 51 | **標 `no_source_tcm` 略過**（不硬套西醫原文）|
| Pilot 已完成 | 10 | `--resume` 跳過 |
> 預估可接地 ~184–212 支。

### Track B — 醫美/外科 non-nhi（去重 77 支，含 35 組雙診所、約 42 種療程）
| 層 | 類別 | 支數 | 處理 |
| :--- | :--- | ---: | :--- |
| Tier 1 | 一般皮膚/血管微創 | ~16 | NHS `/conditions/` 接地 |
| Tier 2 | 經典整形/大眾微整 | ~18 | **擴白名單**後走 NHS `/tests-and-treatments/cosmetic-procedures/`（先查核現行 200 URL）|
| Tier 3 | 品牌儀器/再生醫美 | ~43 | **標 `no_source_medispa` 略過，待日後**由診所提供核定來源 |
> 雙診所同 slug 共用同一權威原文。醫美可接地 ~34 支（Tier1+2）。
> **所有醫美候選一律過 `medispa_safety_gate`，並強制風險/個體差異揭露。**

## 1. 任務拆解

- **T1 全量 URL 對照表** `62-URL-MAP.json`：掃 `visual_assets` 314 nhi-* ＋ 77 醫美，逐支標 `source_url` 或 `skip_reason`（`no_source_tcm`／`no_source`／`no_source_medispa`），標 `track`（A/B）與 `tier`（醫美）。產出後由 Claude/使用者核對覆蓋清單。
- **T2 擴白名單** `data/icd10/source_allowlist.json`：增列 NHS `/tests-and-treatments/cosmetic-procedures/` 前綴（OGL 授權）；先 HTTP 查核各 Tier 2 現行 200 URL，404 者改標 `no_source`。此為 config 新增，不動既有條目。
- **T3 醫美合規閘** `medispa_safety_gate`（新增於 `src/visual/edu_generator.py` 或獨立模組）：依《醫療法》§85/§86 擋 5 類——(1) 誇大療效/最高級（逆齡、零恢復期、永不復發、唯一、最強…）；(2) 價格促銷誘導（特價、買一送一、免費體驗、分期…）；(3) 保證結果/絕對安全/無副作用；(4) 外泌體/PDRN 等逾越衛福部核准適應症宣稱→強制降階為原理說明＋「依核准範圍與專科醫師評估」；(5) **強制正向揭露**「效果因個人體質而異」「術後可能紅腫/瘀青/併發症，須專科醫師親自評估」。醫美候選未過即標 `safety_fail`。
- **T4 批次執行器** `scripts/run_nhi_edu_grounding_batch.py`（擴充 Pilot 腳本）：`--url-map`、`--batch-size 40`、`--offset`、`--resume`、`--dry-run`、`--track A|B`；維護 `data/icd10/_nhi_edu_candidates/_checkpoint.json`（每支狀態 `done/no_source*/scrape_fail/safety_fail/llm_fail`＋錯誤碼＋時間戳，逐支即時 flush）；嚴守 `llm_lock`＋`crawl_delay`＋`max_attempts=3`；單支失敗記錄後跳下一支，不中斷整批。醫美候選走 `medispa_safety_gate`。
- **T5 分批執行**（非尖峰）：A 軌可接地 ~184–212 支分 **5 批×40**；B 軌 Tier1+2 ~34 支 **1 批**。每批完成先驗成功率 ≥90% 且無 Firecrawl/LLM 異常再續；任一批失敗率 >20% 或遇 WAF/中斷→**停下回報 Claude**。候選寫 `data/icd10/_nhi_edu_candidates/<topic_key>.json`（`status=candidate`、`applied=false`、provenance＋safety）。
- **T6 品質報告與預審清單** `62-QUALITY-REPORT.md`（＋JSON）：總數/可接地/各略過數/失敗數、接地率、safety 通過率（目標 100%）、現有 edu vs 候選可改善點；**分兩組預審索引**——nhi 一般醫學（一次預審）、醫美（較嚴審核，標示合規檢查結果）。
- **T7 全 mock 單元測試**：URL map 解析與三種 skip、`medispa_safety_gate` 五類擋關與強制揭露、checkpoint/`--resume` 不重複、單支失敗不中斷、正式 `clinic.db` 唯讀不變。

## 2. 紅線（不可違反）
- 正式 `clinic.db`/`rag.db` 全程唯讀；`golden/`、`blind/`、`nhi400_manifest.json`、`nhi200_v2_manifest.json` 真值 SHA-256 前後不變。
- 不改 `edu_json` 本體、不改藍圖/scene、**不重算影片**、不自動入庫、不排程、不 push、不重啟服務。
- 候選一律進 `data/icd10/_nhi_edu_candidates/`（與 58–61 隔離，不覆蓋）。
- 醫美候選一律過 `medispa_safety_gate`；Tier 3 不硬抓無關網頁。
- 遇計畫外變更或阻斷先回報 Claude，不得自行擴大範圍。

## 3. 驗收條件
1. `62-URL-MAP.json` 完整涵蓋 314 nhi-* ＋ 77 醫美，每支標 `source_url` 或 `skip_reason`、`track`、（醫美）`tier`。
2. 所有 `source_url != null` 項目處理完成，成功候選比例 **≥90%**，臨床/醫美安全 Gate **100%** 通過。
3. `medispa_safety_gate` 五類規則有測試覆蓋且醫美候選全數套用；含強制風險揭露。
4. `_checkpoint.json`＋`62-QUALITY-REPORT.md` 完整記錄每支狀態與失敗原因；重跑 `--resume` 0 重複寫入。
5. 全 mock 單元測試通過；`clinic.db`/`golden/`/兩份 manifest SHA-256 全數不變；未 push。
6. 預審清單分「nhi 一次預審」「醫美較嚴審核」兩組，供後續入庫 phase 使用。

## 4. 執行順序與關卡
T1→T2/T3（並行）→T4→**T7 先跑通 mock 測試（D1）**→（**使用者授權後**）T5 分批→T6（T6 報告測試於 T6 後補）。
Track A 與 Track B Tier1+2 可同一批次器執行；Tier 3 僅在 T1 標記略過，不執行生成。

## 5. 已納入 PLANCHECK 建議（D1–D4，agy PASS）
- **D1**：T7 全 mock 測試前置至 T4 後、T5 前跑通（確認 `medispa_safety_gate`/checkpoint/`--resume`/失敗隔離無 bug 再啟動 ~6h 實跑）。已反映於 §4 順序。
- **D2**：`medispa_safety_gate` 實作為**獨立模組 `src/visual/medispa_safety.py`**（不直接改 `edu_generator.py`，降回歸風險）；醫美 grounded prompt **明文要求** LLM 輸出「個體差異＋術後風險＋專科醫師評估」，避免 35B 連續 `safety_fail`。
- **D3**：批次執行器對同一 `source_url` **快取 markdown＋provenance**，雙診所（凡登/緻妍）同 slug 共用，減少 Firecrawl/遠端重複請求。
- **D4**：啟動 T5 前**核對** `data/icd10/_nhi_edu_candidates/` 既有檔與 `git status`，確保新舊批次無衝突、`--resume` 0 重複寫入。

> 狀態：agy `62-PLANCHECK` = **PASS（0 阻斷）**，D1–D4 已回寫。**待使用者授權後**由 agy 分批執行。
