# 60-PLAN：多來源權威接地 — 啟用 MedlinePlus（英）＋健康九九（繁中原生）

> 作者：Claude（Planner）｜日期：2026-11-29｜狀態：草案，待 agy PLANCHECK／PRECHECK
> 專案：`./clinicbrain`｜代理工作目錄：`cd /home/hsuyungfeng/DevSoft/clinicbrain`（絕對路徑）
> 前置依賴：Phase 58（接地管線）、**Phase 59（重試＋記錄原因，先完成可提高真·原文接地率）**

## 0. 背景與定位
58 的三個候選（J06.9／J45.909／H66.90）**全部接 NHS（英文）**，白名單裡的 MedlinePlus 與健康九九尚未實際使用。
- **健康九九**（`health99.hpa.gov.tw`）：台灣政府繁中原生衛教 → **免翻譯**，最貼近台灣病患語境，應為繁中首選。
- **MedlinePlus**（`medlineplus.gov`）：NIH 英文、公眾領域 → 作為**英文權威交叉來源**（與 NHS 互補、互相查核）。
目標：把接地管線從單一來源（NHS）擴為多來源，提升繁中原生覆蓋與跨來源可信度。

## 1. 現況（Claude 已確認）
- 白名單 `data/icd10/source_allowlist.json` 已含三來源（58 建立）。
- `src/visual/firecrawl_grounding.py::extract_and_validate_candidate(entry, source_url, ...)` 已可對任意白名單 URL 擷取；目前候選檔名為 `<topic_key>.json`（單一檔，未分來源）。
- 管線語言無關：`/scrape` 取原文 → grounded prompt 要求「依原文彙整為繁體中文」；繁中原文（健康九九）同樣適用（LLM 直接彙整，不需翻譯）。

## 2. 任務（MVP：先對 58 的 3 個試點 ICD 做多來源）
- **T1 來源↔ICD URL 對照（關鍵前置，PRECHECK 先查）**
  - 為 J06.9（感冒）、J45.909（氣喘）、H66.90（中耳炎）各找出 **MedlinePlus** 與 **健康九九** 的對應文章 URL，建 `data/icd10/source_url_map.json`（`icd10_code → {nhs, medlineplus, health99}`）。
  - 每個 URL 都要過白名單＋robots；健康九九遵守 `Crawl-delay: 1`。找不到對應文章就在 map 標 `null` 並於 SUMMARY 說明。
- **T2 候選檔分來源（避免覆蓋）**
  - 候選檔名改帶來源：`data/icd10/_candidates/<topic_key>__<source>.json`（`source ∈ nhs|medlineplus|health99`）。保留 58 既有 NHS 檔（必要時遷移命名，但**不改內容**）。
  - 每檔 `provenance.source_name` 標明來源與授權（NHS=OGL、MedlinePlus=Public Domain、健康九九=政府公開）。
- **T3 多來源擷取**
  - 以 `extract_and_validate_candidate` 對 map 內每個非空 URL 跑擷取；健康九九路徑**跳過翻譯語氣**（繁中原生，grounded prompt 改為「請依原文精煉為繁體中文衛教，勿改寫臨床事實」）。
  - 失敗（robots／WAF／抽取空／護欄不過）記錄並續跑；沿用 Phase 59 的 `max_attempts` 重試（若 59 已合併）。
- **T4 跨來源彙總報告（唯讀，不自動合併入庫）**
  - `scripts/eval_grounding_quality.py` 擴充：每個 ICD 列各來源的接地狀態、真·原文接地率、哪些來源有／缺、是否有跨來源明顯矛盾（規則式比對關鍵詞，不做 LLM 仲裁）。
  - **不自動挑選或合併來源**；多來源候選並列，供醫師審核時擇優或綜合。
- **T5 測試**
  - source_url_map 載入與白名單一致性、分來源候選檔命名不覆蓋、健康九九繁中路徑不觸發翻譯分支、報告多來源彙總。全 mock（不打網路／LLM／DB）。

## 3. 紅線（不做）
- 不碰 `golden/`、`blind/` 真值；不自動入庫、不自動合併來源、不自動算動畫、不排程。
- 不改既有 58 候選檔「內容」（僅允許為分來源而重新命名，內容與 provenance 不變）。
- 不改 `primary_care_36_catalog.json`、manifest。
- 不爬付費／WAF 封鎖（台灣e院）來源；健康九九遵守 Crawl-delay。
- 不寫 `clinic.db`／`rag.db`；不 push、不重啟服務；不改 `doctor-toolbox-post/firecrawl/*`。

## 4. 驗收條件
1. `source_url_map.json` 覆蓋 3 個試點 ICD × 3 來源（缺的標 null 並說明）。
2. 對至少 **2 個來源 × 3 個 ICD** 實跑擷取，產出分來源候選檔（帶 provenance 與授權標注），其中健康九九至少 1 筆成功（繁中原生）。
3. 跨來源彙總報告 `reports/grounding/<YYYYMMDD>.{json,md}` 列出每 ICD 各來源接地狀態與真·原文接地率。
4. `git diff --stat` 僅涉及：`src/visual/firecrawl_grounding.py`、`scripts/eval_grounding_quality.py`、`data/icd10/source_url_map.json`、候選檔、報告、新測試檔；**未改** `golden/`、catalog、manifest。
5. 執行前後 `golden/` SHA-256 與 catalog hash 不變。

## 5. §讨论项（agy 於 PLANCHECK 回覆）
- D1：健康九九是否有這 3 個 ICD 的對應衛教文章、URL 穩定性（是否動態 query/需登入）；若覆蓋不足，是否先只做 MedlinePlus＋NHS，健康九九列待擴。
- D2：多來源候選並列後，報告要不要給「建議首選來源」提示（Claude 傾向：繁中原生健康九九 > NHS/MedlinePlus 翻譯），或純並列交醫師判斷。
- D3：與 Phase 59 的執行順序——建議 59 先落地（重試降 fallback），60 再接；或兩者合併一次執行。
