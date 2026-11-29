# 58-PLAN：Firecrawl × ICD-10 權威接地 — FAQ／動畫自動生成與品質改善（MVP）

> 作者：Claude（Planner）｜日期：2026-11-29｜狀態：草案，待 agy PLANCHECK／PRECHECK
> 專案：`./clinicbrain`｜遵循 `clinicbrain/AGENTS.md`（尤其 §Ground Truth Immutability L221、唯讀連線）
> 代理工作目錄：`cd /home/hsuyungfeng/DevSoft/clinicbrain`（一律用絕對路徑）

## 0. 目標
以**自架 Firecrawl（Docker，localhost）**從權威來源擷取 ICD-10-CM 衛教內容，經結構化萃取產出**升級候選**，餵進既有 `icd10_enrichment` → 提升 FAQ／動畫（RAEA）內容品質；並為每個 scene 建立**出處接地（provenance）**與**事實一致性／臨床安全**品質量測。
**所有產物只到「候選＋報告」層級，入庫前必須人工醫師審核；嚴禁觸碰 `golden/`、`blind/` 真值。**

## 1. 現況（Claude 已讀碼確認）
- 目錄 `data/icd10/primary_care_36_catalog.json`：36 主題，IR 含 `scenes[].blueprint/caption/params`。
- 萃取 `scripts/enrich_icd10_primary_care.py` + `src/visual/icd10_enrichment.py`（支援 `--use-llm` 本地 LLM、整批驗證、exit 2 拒寫）。
- 動畫 `src/visual/raea_pipeline.py`（含 `DEFAULT_REEL_DISCLAIMER`）；manifest `data/visual/nhi200_v2_manifest.json`、`nhi400_manifest.json`。
- 品質 `scripts/eval_blueprint_classifier.py`（對 `golden/physician_labeling_sheet.xlsx`，門檻 0.85）、`scripts/run_daily_gap_check.py`（`src/batch/gap_checker.py`）。
- 爬蟲合規基建 `src/scraper/policy.py`（白名單＋robots＋SSRF 公網檢查＋TLS pinning＋bot-challenge）、`fetch.py`、`site_crawler.py`。
- Firecrawl 已在棧內（`src/services/anydoc_parser.py` 包 `anydoc` Rust 執行檔）。

## 2. 設計原則
- **100% 本地**：Firecrawl 以 Docker 跑 localhost，萃取用本地 llama-server，不外送任何診所資料。
- **出處優先**：無可追溯權威出處的內容一律標「待審」，不得入庫。
- **授權優先序**：① 公眾領域 MedlinePlus（NIH）② 政府 OGL（NHS.uk，需標注）③ 台灣政府衛教（國健署健康九九、台灣e院）。**本期只用 ①②③，排除付費與版權不清來源。**
- **真值不可變**：Firecrawl 任何輸出嚴禁寫入／反向對齊 `golden/`、`blind/`。

## 3. 任務（MVP）
- **T1 Firecrawl Docker 自架（本地服務）**
  - 以官方 `docker compose` 起自架 Firecrawl，綁 `127.0.0.1`（不對外），記錄埠（對照 `notes/local-ports.md`，避開 4200/8080/15432）。
  - 健康檢查腳本確認 `/scrape`、`/extract` 可用；服務設定寫入 `docs/` 或 `infra/`，**不**提交任何金鑰。
- **T2 來源白名單與法遵清單**
  - 新增 `data/icd10/source_allowlist.json`：列出允許網域（medlineplus.gov、nhs.uk、health99.hpa.gov.tw、sph.nhi.gov.tw 等）＋各來源授權註記。
  - 接進 `src/scraper/policy.py` 的 `check_url_allowed`，Firecrawl 只對白名單網域發請求，前置 robots 檢查。
- **T3 擷取→萃取管線 `src/visual/firecrawl_grounding.py`**
  - `/scrape` 目標頁→乾淨 Markdown；`/extract` 給**對齊現有 IR 的 JSON schema**（`title/keywords/pathology_mechanism caption/scene params`）。
  - 每筆輸出附 `provenance`：`source_url + 擷取日期(UTC) + content SHA-256 + license`。
  - 產物為**候選檔**（`data/icd10/_candidates/<icd>.json`），**不**直接改 `primary_care_36_catalog.json`。
  - 失敗（bot-challenge／robots 禁止／抽取為空）記錄並續跑下一碼，不中斷整批。
- **T4 接既有萃取與驗證**
  - 候選餵 `icd10_enrichment.enrich_with_llm` 的驗證路徑；通過驗證者標 `status: "candidate"`、`applied: false`，列入人工審核清單。
  - **不自動寫回目錄、不自動觸發動畫生成。**
- **T5 品質量測升級 `scripts/eval_grounding_quality.py`**
  - (a) **接地率**：有 provenance 的 scene 佔比。
  - (b) **事實一致性**：LLM-as-judge 比對 `caption vs 擷取原文`（非比對 GT 標註），輸出 factuality 分數與不一致清單。
  - (c) **臨床安全 gate**：偵測治療建議／劑量／處方字樣、確認 disclaimer 存在；任一違反標 FAIL。
  - 報告輸出 `reports/grounding/<YYYYMMDD>.{json,md}`，純讀候選＋原文，不寫 production DB。
- **T6 覆蓋率擴充建議（唯讀）**
  - 用 `src/soap/icd10_stats.get_top_clinic_diseases` 的真實門診頻率，列出 36 主題未覆蓋的高頻 ICD-10-CM 碼，作為下一批擷取候選（只出清單，不實作）。
- **T7 測試**
  - `tests/` 新增：source_allowlist 阻擋非白名單、provenance 欄位完整、安全 gate 攔截治療建議字樣、事實一致性 judge 的解析。全部 mock（不實打 Firecrawl／網路／LLM），用 fixture Markdown。

## 4. 紅線（不做）
- 不寫入／反向對齊／修改 `golden/`、`blind/` 任何檔案（AGENTS.md L221）。
- 不自動改 `data/icd10/primary_care_36_catalog.json` 或任何 manifest；候選一律經人工醫師審核才入庫。
- 不自動觸發 RAEA 動畫算繪、不接夜間排程（本期只建管線與報告）。
- 不爬付費／版權不清來源；Firecrawl 不對外曝露、不提交金鑰。
- 不碰 `clinic.db`／`rag.db` 寫入；品質腳本與候選產出全程唯讀 production DB。
- 不 push、不重啟 `clinicbrain-*` 服務（部署由 Claude 確認後執行）。

## 5. 驗收條件
1. Firecrawl Docker 於 localhost 起成功，健康檢查腳本 `/scrape`＋`/extract` 皆回應（貼證據於 SUMMARY）。
2. 對**至少 3 個現有 ICD 碼**（如 J06.9、J45.909、H66.90）實跑 scrape→extract，產出帶完整 provenance 的候選檔；全部來自白名單公眾領域／OGL 來源。
3. 安全 gate 能攔截一筆植入的「治療建議」測試樣本（FAIL），正常衛教樣本 PASS。
4. `eval_grounding_quality.py` 產出接地率／factuality／安全三項報告（JSON＋MD），數字可複核。
5. `git diff --stat` 僅涉及：`src/visual/firecrawl_grounding.py`、`scripts/eval_grounding_quality.py`、`data/icd10/source_allowlist.json`、Firecrawl compose/設定檔、新測試檔；**未改** `primary_care_36_catalog.json`、`golden/`、manifest。
6. 執行前後 `golden/` 的 SHA-256 不變、`primary_care_36_catalog.json` hash 不變。

## 6. 待 agy PRECHECK 查清（寫 PLANCHECK 前）
- **A Firecrawl 自架**：本機是否已有 Docker？官方自架 compose 需要哪些相依（Redis/Playwright service）、資源占用、可否純 localhost？`/extract` 是否需外部 LLM key，能否改指向本地 llama-server（:8080）？若 `/extract` 綁雲端 LLM 則本期改用 `/scrape`＋既有 `enrich_with_llm` 本地萃取。
- **B 來源與授權**：MedlinePlus（公眾領域）、NHS.uk（OGL）、國健署健康九九、台灣e院的 robots.txt 是否允許、ToS 是否禁止程式擷取、繁中內容覆蓋度。
- **C 埠衝突**：Firecrawl 預設埠對照 `notes/local-ports.md`（4200 Prefect／8080 LLM／15432 PG 已佔）。
- **D IR schema 對齊**：現有 `icd10_enrichment` 的 scene params 欄位，`/extract` 的 JSON schema 要怎麼對齊才能直接餵驗證。

## 7. §6 討論項（agy 於 PLANCHECK 回覆）
- D1：`/extract` 若只能接雲端 LLM（違反 100% 本地），是否降級為「`/scrape` 取 Markdown → 本地 `enrich_with_llm`」兩段式，Firecrawl 只負責抓取與清洗。
- D2：事實一致性 LLM-as-judge 以本地 Ornith 模型是否足夠可信，還是先做規則式（關鍵詞／數值比對）+ 人工抽查。
- D3：ICD-10-CM vs WHO ICD-10／ICD-11 對應碼是否本期就存（未來相容），或列後續。
