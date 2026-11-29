# 58-PLANCHECK：Firecrawl × ICD-10 權威接地（MVP）審查報告

> **審查日期**：2026-11-29 17:24 CST  
> **審查人員**：agy (Plan Checker)  
> **審查對象**：`/home/hsuyungfeng/DevSoft/clinicbrain/.planning/phases/58-firecrawl-icd10-grounding/58-PLAN.md`  
> **操作原則**：嚴格唯讀審查、不改程式、不觸碰 `golden/`／`blind/`、不寫 production DB。

---

## 審查結論：【FAIL】（存在 2 項阻斷項 B1、B2；採納 D1 兩段式並複用現有 `:3002`、排除台灣e院後即可 PASS）

`58-PLAN.md` 在出處接地、候選隔離、人工審核與真值保護（`AGENTS.md` L221）上架構極佳；但 PRECHECK 實測發現本機環境與目標站點有兩項關鍵衝突，須微調 T1–T3 後方可實作。

---

## 阻斷項（Blocking Issues）

### B1: 現有 Firecrawl 容器已佔用 `:3002`，且 `/extract` 無 LLM 設定、無法走本地 `llm_lock` 與醫療護欄
* **實測事實（見 `58-PRECHECK.md`）**：
  1. 本機已存在一套由 `/home/hsuyungfeng/DevSoft/doctor-toolbox-post/firecrawl` 啟動的 `firecrawl-api-1`（連同 Redis、RabbitMQ、nuq-postgres、FoundationDB、Playwright），正在監聽 `0.0.0.0:3002`。若在 `clinicbrain` 再起第二套預設 compose，**將直接撞埠失敗**。
  2. 現有 `firecrawl-api-1` 環境變數中 `OPENAI_BASE_URL=`、`MODEL_NAME=`、`OLLAMA_BASE_URL=` 皆為空值，**`/extract` 目前無可用模型**。
  3. 即使讓 Firecrawl 連到 `:8080`，Firecrawl 內部 `/extract` 請求不會經過 `clinicbrain` 的 `src/pageindex/llm_lock.py`，有併發撞鎖風險，且無法直接套用 `validate_summary()` 的零數字／禁劑量規則。
* **修訂要求**：
  - **T1**：改為**複用既有 `:3002` Firecrawl 實例**（並建議確認僅綁定 `127.0.0.1:3002`、登記於 `notes/local-ports.md`），不重複啟動第二套 compose。
  - **T3 & 驗收條件 1**：採納 §7 **D1**，降級為兩段式：**Firecrawl `/scrape` 取乾淨 Markdown → 由 `clinicbrain` 本地 `enrich_with_llm`（走 `llm_lock` + `:8080`）萃取四段 JSON 並過 `validate_summary()`**；驗收條件 1 改為驗證 `/scrape` 回應，不強制要求 Firecrawl `/extract`。

### B2: 台灣e院前置 WAF 封鎖程式擷取
* **實測事實**：對 `https://sp1.hso.mohw.gov.tw/robots.txt` 唯讀請求直接回傳 WAF 封鎖頁面（`The requested URL was rejected`）。
* **修訂要求**：從本期 `source_allowlist.json` 移除台灣e院，本期白名單聚焦 **國健署健康九九（`health99.hpa.gov.tw`，繁中）＋ MedlinePlus（`medlineplus.gov`，公眾領域）＋ NHS.uk（`www.nhs.uk`，OGL，注意小寫 `/conditions/` 路徑）**。

---

## §7 討論項（D1–D3）回覆

### D1：`/extract` 是否降級為「`/scrape` 取 Markdown → 本地 `enrich_with_llm`」兩段式？
* **建議**：**強烈建議採納兩段式**（詳見 B1）。Firecrawl 專責網頁清洗為 Markdown，`clinicbrain` 掌控本地 LLM 鎖、prompt 醫療規範（零阿拉伯數字、禁劑量、繁體中文）與失敗降級。

### D2：事實一致性 LLM-as-judge（Ornith）vs 規則式＋人工抽查？
* **建議**：**採用「規則式前置檢查 ＋ 本地 Ornith LLM 事實核對（經 `llm_lock`）」雙軌**，並由人工醫師抽查。規則式先確保關鍵實體、禁詞、數字、免責聲明不違規；LLM-as-judge 僅協助抓出「`caption` 與 `scrape` 原文明顯矛盾」之項目作為警告欄位。

### D3：ICD-10-CM vs WHO ICD-10／ICD-11 對應碼是否本期就存？
* **建議**：**列為後續 phase**。本期候選 JSON 僅需預留可選結構（如 `"code_system": "ICD-10-CM"`），不額外投入時間建置跨版本對應表。

---

## 合規與安全性確認
* **`AGENTS.md` L221（真值不可變）**：確認本計畫 T3–T5 僅產出 `data/icd10/_candidates/` 與 `reports/grounding/`，不讀寫 `golden/`、`blind/`，合規。
* **唯讀連線機制**：T5/T6 純讀資料庫或本地快取，不寫 `clinic.db`／`rag.db`，不受影響。
