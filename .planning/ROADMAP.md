# Roadmap: clinicbrain — Taiwan Clinic Medical PageIndex RAG System

## Overview

從台灣健保開放資料出發，建立結構化資料庫與四段式 PageIndex 臨床推理樹，串接本地 LLM、多診所健保機構代碼架構、文件擷取、官方 API 整合，並完成認證強制、快取優先查詢、匿名一般諮詢與醫師審核閘門下的夜間批次。v1.3 新增臨床端能力，支援外部系統（doctor-toolbox.com）推播文字與語音紀錄，確定性 S/O/A/P 切分、特徵擷取、個資去識別化與專屬醫師檢索。

## Milestones

- ✅ **v1.0 Taiwan PageIndex RAG 基礎系統** — Phase 1–5（2026-09-29 完成）— [歸檔](milestones/v1.0-ROADMAP.md)
- ✅ **v1.1 上線就緒與成本優化** — Phase 6–9（2026-10-02 完成）— [歸檔](milestones/v1.1-ROADMAP.md)
- ✅ **v1.2 診所資料優先與一般疾病簡易資訊** — Phase 10–13（2026-10-06 完成）— [歸檔](milestones/v1.2-ROADMAP.md)
- ✅ **v1.3 臨床語音與 SOAP 紀錄擷取** — Phase 14（2026-10-07 完成）— [歸檔](milestones/v1.3-ROADMAP.md)
- ✅ **v1.4 臨床衛教提煉與進階防護** — Phase 15–18（2026-10-08 完成）
- 🚧 **v1.5 臨床操作體驗與 AI 協同工作流** — Phase 19+（進行中）

## Progress

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 10. 技術債基礎清理 | 3/3 | Complete | 2026-10-02 |
| 11. 診所資料優先檢索 | 4/4 | Complete | 2026-10-03 |
| 12. 一般疾病內容生成與審核 | 6/6 | Complete | 2026-10-05 |
| 13. 真實 LLM 批次實跑驗證 | 2/2 | Complete | 2026-10-06 |
| 14. 臨床語音與 SOAP 紀錄擷取 | 3/3 | Complete | 2026-10-07 |
| 15. 臨床 SOAP 衛教提煉與審核流 | 3/3 | Complete | 2026-10-07 |
| 16. 定時自動化同步與批次提煉排程 | 3/3 | Complete | 2026-10-08 |
| 17. 定時一般醫學知識補充與批次擴充 | 3/3 | Complete | 2026-10-08 |
| 18. 各診所資料上傳與管理 Web App | 3/3 | Complete | 2026-10-08 |
| 19. Web 管理介面臨床體驗升級與 AI 輔助生成 | 3/3 | Complete | 2026-10-08 |
| 20. LLM 空閒時間衛教答案自動生成器 | 3/3 | Complete | 2026-10-12 |
| 21. 臨床決策推理樹提煉、審核與檢索擴展 | 3/3 | Complete | 2026-10-12 |
| 22. RAG 提問檢索優化、BM25 排序與結構化衛教生成 | 3/3 | Complete | 2026-10-14 |
| 23. 競品／合作機構網站擷取器 | 3/3 | Complete | 2026-10-14 |
| 24. 上傳中心增強（名稱欄位與網址解析） | 3/3 | Complete | 2026-10-14 |
| 28. 病人端對話式諮詢與預生成 QA | 11/11 | Complete | 2026-10-19 |
| 29. 一般醫學視覺解說卡（MVP） | 5/5 | Complete | 2026-10-19 |
| 30. 資料驅動的視覺場景引擎 | 6/6 | Complete | 2026-10-20 |
| 31. 由 PageIndex 自動生成動畫草稿、待簽核動畫分頁、診所優先 | 5/5 | Complete | 2026-10-20 |
| 32. 診所核准資產自動昇華一般醫學與語意動作繪圖引擎升級 | 2/2 | Complete | 2026-10-21 |
| 33. 專科解剖對照與修復歷程語意繪圖全面升級 | 2/2 | Complete | 2026-10-21 |
| 39. 台灣健保 200 大核心疾病視覺動畫規模化 | 4/4 | Complete | 2026-11-07 |
| 40. 台灣健保 201-400 大次級盛行疾病動畫管線與全景索引擴充 | 4/4 | Complete | 2026-11-09 |
| 41. 動態規格標準化與 3D 臨床解剖探索 | 3/3 | Complete | 2026-11-11 |
| 43. 自動化動態解說動畫影片佇列 | 3/3 | Complete | 2026-11-12 |
| 44. 次世代生動向量視覺引擎全面升級 | 3/3 | Complete | 2026-11-11 |
| 45. 3D 臨床解剖 WebGL 檢視組件實裝 | 3/3 | Complete | 2026-11-13 |
| 46. 系統衛生、安全加固與回歸修復 | 3/3 | Complete | 2026-11-13 |
| 57. 動畫藍圖分類、黃金標準與旁白 A/B 測試 | 2/4 | PAUSED / BLOCKED（57-02 T6 已完成，但未達 85% 凍結門檻：原始準確率 83.3%） | — |

## Phase Details

### Phase 15: 臨床 SOAP 衛教提煉與審核流 (已完成)

**Goal**: 在維持公開端點嚴格隔離的前提下，建立醫師審核工具，將去識別化之 SOAP Assessment/Plan 臨床照護摘要提煉轉化為衛教問答草稿（pending 狀態），經醫師簽核後方可發布至診所 FAQ 或推理樹供查詢引用。
**Status**: Complete (10/10 單元測試、5/5 步驟業務閉環實機通過)

### Phase 16: 定時自動化同步與批次提煉排程 (已完成)

**Goal**: 建立夜間自動化排程機制，整合外部系統（doctor-toolbox.com / EHR）推播同步，於離峰時間自動對未提煉之 SOAP 紀錄執行分組提煉並生成 pending 草稿，支援醫師晨間審核通報。
**Status**: Complete (1002/1002 測試通過、Fail-Closed 防護、正式庫零污染)
**Scope**:
  1. 擴充 `src/batch/runner.py` 與 `scripts/run_nightly_batch.py`，整合前置 SOAP 衛教提煉。
  2. 實作 `src/sync/soap_sync_runner.py` 前置增量同步，強化去識別化與 URL 防護。
  3. 提供 Systemd Timer 排程範本與 `scripts/review_faq.py pending-summary` 晨間通報工具。

### Phase 17: 定時一般醫學知識補充與批次擴充 (已完成)

**Goal**: 建立通用醫學知識庫之定時自動補充機制，透過本地 LLM 離峰批次生成常見疾病衛教與健保給付指引，經既有審核閘門安全擴增 general 知識庫。
**Status**: Complete (1012/1012 測試通過、種子擴充至 15 主題、斷點續跑、正式庫零污染)
**Scope**:
  1. 擴充通用疾病種子清單（高血壓、糖尿病、氣喘、蕁麻疹等 8 大主題、32 題）。
  2. 自動化離峰批次生成管線（支援 `--general-only`、`--skip-general` 與斷點續跑）。
  3. 待審一般衛教問答審核流擴充（支援 `--category` 篩選）與 E2E 閉環驗收。

### Phase 18: 各診所資料上傳與管理 Web App (已完成)

**Goal**: 提供直覺友善的輕量 Web 介面，供各診所人員上傳診所文件（DOCX/XLSX/PDF）、檢視 SOAP 紀錄與溯源、並提供視覺化醫師簽核與營運資訊管理介面。
**Status**: Complete (15/15 測試通過、全套回歸 1013 通過、Fail-Closed 隔離、正式庫零污染)
**Scope**:
  1. 檔案上傳與自動處理介面（DOCX / XLSX / PDF 上傳、去識別化與價格清洗）。
  2. 視覺化醫師簽核儀表板（pending 草稿卡片、溯源病歷對照、一鍵核准/駁回）。
  3. 獨立 source_type='web_upload' 審核閘門防禦（避免 clinic_upload 恆可見造成 Fail-Open）。
  4. 多診所權限隔離與 verify_admin_key 認證安全。

### Phase 19: Web 管理介面臨床體驗升級與 AI 輔助生成 (已完成)

**Goal**: 依據臨床實機操作回饋，全面美化 Web App 管理介面，並新增「全選／反選／批量簽核」與「本地 LLM 自動生成衛教解答」功能，打通從純題目到完整衛教問答之高效率審核閉環。
**Status**: Complete (32/32 測試全過、批量簽核、AI 輔助生成、全選反選與浮動工具列)
**Scope**:
  1. 批量簽核 API（`POST /api/v1/admin/review/batch`）與單題 AI 生成衛教答案 API（`generate-answer`）。
  2. UI 全面美化（現代醫療科技感、微陰影與流暢卡片、讀取狀態骨架屏）。
  3. 簽核列表批量控制項（全選、反選、清除選取、浮動快捷操作列）。
  4. 待審卡片「🤖 AI 生成答案」與「內聯編輯 (Inline Edit)」支援。

### Phase 20: LLM 空閒時間衛教答案自動生成器 (已完成)

**Goal**: 建立雙軌答案自動補齊機制，利用本機 LLM 空閒時間（Web 非同步單佇列背景 Worker 與夜間批次離峰排程），自動將上傳文件或種子中「答案待補齊」之 pending 題目逐題生成合規繁體衛教解答，實現醫師晨間「零等待」直接審核閉環。
**Status**: Complete (25/25 專屬測試通過、跨行程 flock 互斥、480s 逾時放寬、Prompt 思考長度優化、Fail-Closed 待審隔離)
**Depends on**: Phase 19 (Web 批量簽核與單題生成 API), Phase 16 (夜間批次排程)
**Scope**:
  1. 後端背景非同步序列 Worker（`src/pageindex/batch_answer_job.py`）與排程端點（`POST /review/autofill/all`）。
  2. Web App 介面「🚀 一鍵背景自動補齊所有答案」控制按鈕、即時進度條橫幅與 3 秒狀態輪詢。
  3. 夜間批次第 7 階段整合：自動掃描未補齊解答之 pending 題目並離峰批次生成。
  4. 多 Agent 流水線驗收（Agy 3.6 Flash 實作 ➔ Claude 5.5 對抗性審查加固 ➔ 終端全套驗收）。

### Phase 21: 臨床決策推理樹提煉、審核與檢索擴展 (已完成)

**Goal**: 擴展核心四段式臨床推理樹（`page_index_trees`），支援自診所上傳文件與醫療長文自動提煉四段式決策樹草稿（`pending`），在 Web 管理介面新增決策樹視覺化檢視與醫師權威醫囑（`*_physician_notes`）簽核流，並提供嚴格的 Fail-Closed 檢索隔離與 RAG 擴展。
**Status**: Complete (31/31 專屬測試通過、全套回歸通過、Fail-Closed 通道、醫囑保護、正式庫零污染)
**Depends on**: Phase 20 (LLM 答案生成與推論優化), Phase 18 (診所管理 Web App), Phase 01 (PageIndex 核心)
**Scope**:
  1. 資料庫結構擴充與審核核心（`scripts/migrate_page_index_review.py`、`src/pageindex/tree_review.py`、`tree_distiller.py`、後端 Admin API）。
  2. Web App 介面「🌳 臨床推理樹簽核」分頁、四段式卡片視覺化、醫師專屬醫囑填寫與上傳提煉分流。
  3. 多 Agent 流水線驗收（Agy 3.6 Flash 實作 ➔ Claude 5.5 對抗性審查加固 ➔ 終端全套驗收）。

### Phase 22: RAG 提問檢索優化、BM25 排序與結構化衛教生成

**Goal**: 優化臨床衛教提問檢索與本機 LLM 生成品質。在 `search_text` 與 `search_faq_cache` 引入 FTS5 BM25 相關度評分排序（`ORDER BY rank`），擴大 `retrieve_evidence` 檢索召回筆數（4 ➔ 8 筆），並調校 `rag_ask` 衛教 Prompt，使本機模型在嚴守台灣醫療法規（零處方、零價格）前提下，能針對門診處置、日常照護與預防注意事項生成分段結構化且詳盡之回答。
**Status**: Complete (16/16 專屬測試通過、BM25 subquery JOIN 升級、多詞交集加權、MAX_FAQ=8、結構化衛教生成、正式庫零污染)
**Depends on**: Phase 20 (LLM 答案生成與推論優化), Phase 21 (臨床推理樹擴展), Phase 01 (全文檢索核心)
**Scope**:
  1. 全文檢索排序升級：`search_text` 支援 FTS5 BM25 `ORDER BY rank`，改善目前僅依 rowid 順序回傳導致舊資料遮蔽高相關資料之缺陷。
  2. 檢索召回與 Context 擴充：`retrieve_evidence` 放寬 `MAX_FAQ` 由 4 筆擴增至 8 筆（Qwen 128k context 負荷良好），增加居家照護與預防衛教之召回率。
  3. 衛教 Prompt 結構化與長度調校：調整 `build_ask_prompt`，由原 100~250 字放寬為 250~450 字，並引導模型以「門診處置」、「日常/術後照護」、「預防注意」分段說明。
  4. 醫療法規合規與防護回歸：確保擴大字數與檢索後，依然通過 DX-1~6、保證療效、價格屏蔽等所有安全防線，並補充單元測試與端到端測試。


---
### Phase 23: 競品／合作機構網站擷取器（PageIndex 素材自動化）

**Goal**: 建立可設定的網站擷取器，從指定診所網頁（範例：`https://www.nu-vendome.com/location-detail/Taichung/`）擷取結構化資訊（名稱、地址、服務項目、醫師、營業時間等），轉為 PageIndex／FAQ 草稿素材，減少人工逐頁抄錄的人力。
**Status**: Complete (85/85 專屬測試通過、安全網址政策、釘住 IP、節流與 robots、HTML 結構抽取、合規檢驗、唯一寫入路徑、批次編排與抓取前探測鎖、CLI 守門、正式庫零污染)
**Depends on**: Phase 18 (文件上傳與草稿審核), Phase 21 (推理樹審核閘門)
**Scope**:
  1. 擷取器只讀取公開頁面，遵守 `robots.txt`、請求節流與 User-Agent 標示；失敗降級，不影響既有流程。
  2. 擷取結果一律以 `web_upload`（或新審核來源）進入 `pending` 草稿，**不得直接對外可見**；價格、療效、藥品劑量經既有合規檢驗與價格屏蔽。
  3. 擷取來源 URL 與擷取時間寫入 `metadata` 溯源，不保存外部頁面的個人資料（醫師私人聯絡方式等）。
  4. 提供 CLI 與 Web 入口（與 Phase 24 的網址解析選項共用同一擷取模組）。

---
### Phase 24: 上傳中心增強（名稱欄位與網址解析選項）

**Goal**: 於「文件拖曳上傳中心」新增「名稱」欄位，並新增「網站解析」選項，允許貼入網址，由 Phase 23 擷取器解析後進入既有草稿審核流程。
**Status**: Complete (86/86 專屬測試通過、名稱欄位驗證與共用管線抽出、POST /api/v1/admin/upload-url 雙層 SSRF 防禦與 Phase 23 適配器、前端來源切換/名稱欄位/Node 行為測試、正式庫零污染)
**Depends on**: Phase 18 (文件上傳), Phase 23 (網站擷取器)
**Scope**:
  1. 名稱欄位：上傳與網址解析皆須填寫名稱，作為主題／來源顯示名稱（取代僅依檔名產生 `doc-<檔名>` 的限制；舊行為保留為預設值）。名稱需通過去識別化與安全字元檢查。
  2. 網站解析選項：在「提煉與解析目標」旁新增來源切換（檔案／網址），貼入網址後呼叫擷取器，回傳預覽再寫入 `pending` 草稿。
  3. 預覽模式（不寫入資料庫）沿用既有 `preview_only` 語意。
  4. 既有檔案上傳、同名覆蓋與批量上傳行為不得退化；補上相關回歸測試。



---
### Phase 25: 機構代碼選擇、網址解析修復與收尾

**Goal**: 讓上傳中心、臨床 SOAP、向 LLM 提問三處共用可選擇的已建檔診所清單（可新增診所）；修復網址解析的 resolver 錯誤；完成凡登整形外科診所建檔與基本資料。
**Status**: In progress（功能與測試已完成，`25-01-PLAN.md` 已交接 Antigravity；服務內容擷取與營業時間待使用者決定，變更尚未 commit）
**Depends on**: Phase 24 (上傳中心網址解析), Phase 23 (網站擷取器)
**Scope**:
  1. 機構代碼下拉選單與「新增診所」對話框；`GET/POST /api/v1/admin/clinics`，新增不覆寫既有診所。
  2. 網址解析 resolver 修復（`resolver=None`），並補上回歸測試。
  3. 凡登整形外科診所（3503264627）建檔，基本資料來源為地點頁。
  4. 測試隔離：測試後刪除 45 MB 的資料庫副本，避免 `/tmp` 配額耗盡。
  5. 2026-10-15 決定：白名單擴充至 `/service/`（guard 測試已同步）；門診表解析器（`src/scraper/timetable.py`，僅開/休診狀態、不含醫師姓名）已完成並通過測試，寫入 `clinic_hours` 待正式規格。

---
### Phase 26: 病人「先答後導」諮詢流程（階段一，不收集個資）

**Goal**: 建立病人端諮詢的路由規格與可測試邏輯：紅旗 → 已核准診所 FAQ → 已核准一般 FAQ → 沒有資料時誠實說明並送草稿佇列 → 固定預約方式（電話／LINE／官網）。
**Status**: Planned（`26-01-PLAN.md` 已寫，尚未執行；兩項衝突待使用者決定）
**Depends on**: Phase 25 (機構代碼與診所管理), Phase 12/17 (一般衛教 FAQ 與審核閘門)
**Scope**:
  1. 規格文件 `docs/skills/patient-consult-stage1.md`，含醫療廣告禁用語清單。
  2. 路由純函式（不呼叫 LLM），沿用既有審核可見性規則。
  3. 沒有資料時只存問題進草稿佇列，不即時生成答案。
  4. 不收集姓名、電話、身分證、照片；不存對話；不做打分與自動推播。
  5. 待決策：C1 即時 LLM 答案不得直接給病人（採不即時生成）；C2 留資表單屬階段二。

---
### Phase 27: 病人簡易諮詢頁與實機驗證

**Goal**: 為 Phase 26 的 `/api/v1/general/consult` 提供手機優先的病人諮詢頁；以副本資料庫完成四步實機驗證（紅旗、首次生成待審、同題重用、駁回後不再生成）。
**Status**: Planned（`27-01-PLAN.md`；由 agy 執行、Claude 檢查）
**Depends on**: Phase 26 (`ae55510`)
**Scope**: 病人頁（不存問句、不收個資）、靜態與行為測試、副本實測、速率限制文件。不含留資表單與 doctor-toolbox 整合。

### Phase 34: 49 筆推理樹動畫草稿品質強化：黃金測試集、逐筆渲染驗收與接觸表、可覆寫模板欄位、自動產生執行報告

**Goal:** 49 筆推理樹動畫草稿的黃金測試、逐筆渲染驗收、可覆寫模板欄位與風險排序審核
**Requirements**: P34-GOLDEN, P34-RENDER-CHECK, P34-REPORT, P34-TEMPLATE-OVERRIDE, P34-REVIEW-ORDER, P34-DOCS
**Depends on:** Phase 33
**Plans:** 4 plans

Plans:
- [ ] 34-01-PLAN.md — 黃金測試集（Wave 1）
- [ ] 34-02-PLAN.md — 逐筆渲染驗收、接觸表與報告（Wave 1）
- [ ] 34-03-PLAN.md — template_override 欄位與覆寫優先序（Wave 2，正式庫遷移需核准）
- [ ] 34-04-PLAN.md — 風險排序審核與 AGENTS 2.31（Wave 3）

---
### Phase 28: 病人端對話式諮詢與預生成 QA (已完成)

**Goal**: 讓病人端諮詢「先提供價值、後獲取資訊」：以已核准診所專屬資料＋一般醫學資料組稿，簡短、人性化、結尾單一追問與預約邀請；常見問題由夜間批次預生成（待審），即時生成僅處理未命中；查明並修復約 960 秒的生成耗時；修復答案被截斷導致就醫警訊遺失的 bug。
**Status**: Complete（28-01~28-11 全部實作並通過測試與最終審查；28-07 Task 4/5〔專案外 /home/hsu/AGENTS.md tok/s 更正〕待使用者確認；真實服務端到端驗收待實機執行）
**Depends on**: Phase 26 (`/api/v1/general/consult`), Phase 27 (病人諮詢頁), Phase 20 (背景補齊), Phase 9 (夜間批次)
**Scope**:
  1. 耗時根因調查（reasoning／max_tokens／重試）與修復；必要時背景生成＋前端輪詢。
  2. RAG／consult 答案截斷 bug 修復（就醫警訊不得被截斷）。
  3. 組稿結構：價值回答（2～4 句）＋單一追問＋預約／留資邀請；FAITHFUL_SAMPLING 與長度上限。
  4. 夜間批次預生成相似 QA（pending，醫師核准後才公開）。
  5. 不收集個資；留資表單與 doctor-toolbox.com 整合為階段二，不在本期。
  6. 24 小時預生成各主題主體醫學資訊（以 topic_key 追蹤）；伺服器固定單一診所設定（patient_clinic_id）使匿名諮詢可用該診所已核准資料。
**Constraints**: 不得直接寫正式庫；不得啟用 systemd；不得重啟 llama-server；價格屏蔽與繁體中文規則照舊；未審 LLM 內容不得進公開快取（AGENTS 2.24 例外僅限即時標示未審的一般說明）。
**Requirements**: P28-LAT, P28-TRUNC, P28-TPL, P28-PRE, P28-FRESH, P28-ASYNC, P28-CLINIC
**Plans**: 11 plans
Plans:
- [x] 28-01-PLAN.md — 耗時修復：截斷偵測、病人端不重試、共用生成鎖、P28 需求條目（Wave 1）
- [x] 28-02-PLAN.md — 組稿純函式與句界截斷、rag_ask 修復（Wave 1）
- [x] 28-03-PLAN.md — 已核准資料組稿接入病人路由（Wave 2）
- [x] 28-05-PLAN.md — 24 小時新鮮度預生成規劃層（Wave 2）
- [x] 28-07-PLAN.md — 關思考實機探測（非自主，需核准）（Wave 2）
- [x] 28-04-PLAN.md — job 加輪詢與 consult.html（Wave 3）
- [x] 28-06-PLAN.md — 夜間批次階段 8 預生成、CLI（Wave 3）
- [x] 28-09-PLAN.md — 伺服器固定單一診所設定（patient_clinic_id）：匿名諮詢使用該診所已核准資料（Wave 4）
- [x] 28-08-PLAN.md — AGENTS.md 2.25 與 2.6／2.9 例外文件（Wave 5）
- [x] 28-10-PLAN.md — 修復 P28 殘留缺口：已核准證據優先組稿、special 推理樹預生成入庫、LLM 失敗重排（Wave 6）
- [x] 28-11-PLAN.md — 追問分類後退安全網、預生成 prompt 具體警訊強制與 1 次重試（Wave 7）

### Phase 29: 一般醫學視覺解說卡（MVP）(已完成)

**Goal**: 以結構化 IR 與固定模板，為「自體脂肪移植」預生成 4 場景解說卡（共用、一律待審），醫師核准後在病人諮詢頁答案下方顯示，降低手術焦慮並導向預約；不收個資。
**Status**: Complete（29-01~29-05 全部實作、通過 16 檔 313 項驗收測試與全套 1,600 項回歸測試，並完成最終審查）
**Depends on**: Phase 28（`/consult`、job 輪詢、審核閘門慣例）
**Constraints**: 不收個資；LLM 只填說明文字；未審內容不得對外；`src/general/` 隱私守門不得放寬；不得直接寫正式庫。
**Requirements**: P29-SCHEMA, P29-IR, P29-GEN, P29-REVIEW, P29-SERVE, P29-UI, P29-STATS, P29-DOC
**Plans**: 5 plans
Plans:
- [x] 29-01-PLAN.md — 資料表、遷移、IR 驗證與唯一寫入路徑（Wave 1）
- [x] 29-02-PLAN.md — 本地 LLM 預生成 CLI 與醫師審核 CLI（Wave 2）
- [x] 29-03-PLAN.md — 關鍵字比對、諮詢回應帶出動畫、匿名事件計數端點（Wave 2）
- [x] 29-04-PLAN.md — consult.html 解說卡（Wave 3）
- [x] 29-05-PLAN.md — AGENTS 2.26 與目錄文件（Wave 4）

### Phase 30: 資料驅動的視覺場景引擎

**Goal**: 把解說動畫的三種場景做成參數化 blueprint 元件（進度 u 的純函式），新主題只需骨架 JSON（參數＋說明文字），不改 JS；以第二個主題（玻尿酸填充）零 JS 改動證明引擎成立。
**Status**: Complete（30-01~30-06 全部完成；已用真實 llama-server 與真實瀏覽器驗收並修正缺陷；正式環境啟用待使用者核准與醫師重審）
**Depends on**: Phase 29（`visual_assets`、IR 驗證、解說卡、`demo/visual`）
**Constraints**: 參數只收列舉／小整數／短文字／調色盤代號；不放寬 validate_ir；CSP 禁內嵌腳本；不收個資；不直接寫正式庫；正式啟用須使用者核准。
**Requirements**: P30-PARAMS, P30-ENGINE, P30-BUNDLE, P30-PLAYER, P30-VIDEO, P30-PROD, P30-PROOF, P30-DOC
**Plans**: 6 plans
Plans:
- [x] 30-01-PLAN.md — blueprint 參數 schema 單一來源與 IR 向後相容擴充（Wave 1）
- [x] 30-02-PLAN.md — JS 場景引擎（純函式元件、契約測試、確定性與邊界測試）（Wave 2）
- [x] 30-03-PLAN.md — bundle 匯出、通用播放器、MP4 匯出泛化（Wave 3）
- [x] 30-04-PLAN.md — 正式解說卡改用引擎（有 params 時；Wave 3）
- [x] 30-05-PLAN.md — 第二主題（玻尿酸填充）零 JS 改動驗證與「新增 blueprint 指南」（Wave 4）
- [x] 30-06-PLAN.md — AGENTS 2.27、skill 更新與路線圖（Wave 5）

### Phase 31: 由 PageIndex 自動生成動畫草稿、待簽核動畫分頁、診所優先

**Goal**: 由已核准的 PageIndex 推理樹自動生成「原理與手術過程」動畫草稿（LLM 只填受約束的結構化內容，一律待審）；審核頁新增「待簽核動畫」分頁讓醫師看動畫直接簽核；一般醫學與診所專屬動畫並存，病人問到時診所優先。
**Status**: Complete（31-01~31-05 全部實作完成，含資料表擴充遷移、推理樹約束草稿生成、管理審核 API、「🎬 待簽核動畫」分頁與全套測試驗證）
**Depends on**: Phase 29／30（visual_assets、引擎、bundle）、Phase 18／21（管理端與推理樹）
**Requirements**: P31-SCOPE, P31-MIGRATE, P31-AUTODRAFT, P31-API, P31-UI, P31-DOC
**Plans**: 5 plans
Plans:
- [x] 31-01-PLAN.md — visual_assets 加 clinic_id、資料表重建遷移、診所優先選取（Wave 1）
- [x] 31-02-PLAN.md — 由推理樹自動生成動畫草稿（受約束結構化輸出）（Wave 2）
- [x] 31-03-PLAN.md — 管理端動畫審核 API（Wave 2）
- [x] 31-04-PLAN.md — 審核頁「🎬 待簽核動畫」分頁（Wave 3）
- [x] 31-05-PLAN.md — AGENTS 2.28 文件（Wave 4）

### Phase 32: 診所核准即昇華一般醫學與語意動作繪圖引擎升級 (已完成)

**Goal**: 實作用戶指示：1. 各診所審核後就准許進入一般醫學不須再核准（自動昇華入庫與聯邦查詢）；2. 場景 1/2/3 根據文字意義使用專科解剖圖元與 DSL 代碼表現（Surgical Action DSL、剛性固定、神經保護光暈、加壓冰敷雪花、水腫消退與組織重塑），徹底根除圖文不符問題。
**Status**: Complete（32-01~32-02 全部實作完成，155 項全套視覺與自動昇華測試通過、Playwright 契約與全 13 藍圖確定性驗證通過）
**Depends on**: Phase 31（由 PageIndex 自動生成動畫草稿、待簽核動畫分頁、診所優先）
**Requirements**: P32-AUTO-PROMOTION, P32-FEDERATED-QUERY, P32-SEMANTIC-ENGINE, P32-SURGICAL-ACTION
**Plans**: 2 plans
Plans:
- [x] 32-01-PLAN.md — 診所核准即昇華一般醫學與聯邦查詢放寬（Wave 1）
- [x] 32-02-PLAN.md — 語意動作繪圖引擎升級與外科專科解剖圖元擴充（Wave 2）

### Phase 37: 36 項基層疾病升格臨床推理樹與 Text Native Harness² 雙層遞迴 (已完成)

**Goal**: 實作 36 項基層常見疾病全面升格 PageIndex 臨床推理樹（跨診所 general 共用），並將 Native Harness² 雙層遞迴自進化架構擴展至文本端（FAQ 生成與推理樹蒸餾審查）。
**Status**: Complete (45 項專屬測試通過，全庫已簽核推理樹升至 85 筆，正式庫同步完成)
**Depends on**: Phase 36 (ClinicBrain Native Harness²)
**Plans**: 1 plan
Plans:
- [x] 37-01-PLAN.md — 36 項基層 ICD-10 疾病升格與 Text Native Harness² 雙層遞迴

### Phase 38: 全自動診所網站爬取與智能知識提煉引擎 (Automated Clinic Web Scraper & Distiller)

**Goal**: 解決 SPA/動態渲染網站與單頁爬取限制，實作基於 Playwright 的動態頁面擷取器、同網域子頁面自動探索與醫療法規清洗，並將抓取的 Markdown 內文對接既有提煉管線與雙層遞迴審查，在管理後台提供非同步作業端點與即時進度條，一鍵自動產出待審 FAQ 與 PageIndex 臨床推理樹。
**Status**: Planned
**Depends on**: Phase 37 (Text Native Harness² 與基層推理樹架構), Phase 23/24 (網址解析與上傳中心)
**Requirements**: P38-PLAYWRIGHT, P38-CRAWLER, P38-FILTER, P38-DISTILL, P38-API, P38-UI
**Plans**: 1 plan
Plans:
- [ ] 38-01-PLAN.md — 全自動診所網站爬取與智能知識提煉引擎（Wave 1~3）

### Phase 39: 台灣健保 200 大核心疾病視覺動畫規模化（DeepSeek 提煉、24 秒三幕動畫、去重篩選與 Herdr 閉環）

**Goal**: 導入健保署最新統計之台灣基層診所 200 大常見疾病目錄（西醫、中醫、牙醫），以自動化比對精確篩除現有已核准之 88 個主題，介接 DeepSeek API（支援本機 8080 雙模 Fallback）批次生成精確 24 秒（3 幕 × 8 秒）專科向量動畫草稿，並透過 herdr 協同調度 Hermes 監控測試與 Agy 查核修復，達成全自動化研發與醫療合規閉環。
**Status**: Complete (commit 94663f3 全量核准入庫與去重收斂)
**Depends on**: Phase 30（場景引擎）、Phase 32/33（語意動作與專科對照圖元）、Phase 37（基層臨床推理樹）
**Requirements**: P39-CATALOG, P39-DEDUP, P39-DEEPSEEK, P39-24S-ENGINE, P39-SPECIALTY-DSL, P39-BATCH, P39-HERDR-LOOP
**Plans**: 4 plans
Plans:
- [x] 39-01-PLAN.md — 健保 200 疾病目錄建檔、88 既有資產篩除器與 DeepSeek API 客戶端（Wave 1）
- [x] 39-02-PLAN.md — 24 秒三幕動畫藍圖擴展（牙科、中醫、內分泌專科圖元與嚴格 8 秒時長）（Wave 2）
- [x] 39-03-PLAN.md — DeepSeek 驅動之批量生成管線與雙層自癒重試（Wave 3）
- [x] 39-04-PLAN.md — Herdr 多 Agent 協作驗收（Hermes 測試監控 → Agy 查核與自動修復）與全套回歸（Wave 4）

### Phase 40: 台灣健保第 201-400 項次級盛行疾病動畫擴充管線與權威輸入種子 (Complete)

**Goal**: 延續 Phase 39 管線，建檔並擴充台灣健保基層門診第 201 至 400 項常見疾病（西醫 120 項、中醫 50 項、牙醫 30 項），精確與現有 200 大資產進行雙向去重篩選，升級次專科藍圖（眼科、耳鼻喉、泌尿、牙周 GTR、中醫特種針法），介接 DeepSeek / 本機雙模進行規模化 24 秒向量動畫草稿生成與 Herdr 審計入庫。
**Status**: Complete (commit 驗收完成：400 筆全景索引入庫、5 大次專科藍圖擴展、自癒生成管線與 200 筆草稿入庫，總資產收斂為 400 筆)
**Depends on**: Phase 39（台灣健保 200 大核心疾病動畫管線）
**Requirements**: P40-CATALOG-400, P40-DEDUP-200, P40-SPECIALTY-BLUEPRINTS, P40-BATCH-SCALE, P40-HERDR-AUDIT
**Plans**: 4 plans
Plans:
- [x] 40-01-PLAN.md — 健保 201-400 權威種子目錄建檔與全庫去重防禦契約（Wave 1）
- [x] 40-02-PLAN.md — 201-400 專科圖元與藍圖語意擴充（眼科、耳鼻喉、泌尿、牙周再生與中醫特種療法）（Wave 2）
- [x] 40-03-PLAN.md — 201-400 規模化編譯器與 DeepSeek/本機雙模自癒生成管線（Wave 3）
- [x] 40-04-PLAN.md — Herdr 多代理協同驗收、Playwright 抽幀審計與全景矩陣草稿入庫（Wave 4）

### Phase 41: 動態規格標準化與 3D 臨床解剖探索 (Motion-Prompt Integration & BodyVista 3D Anatomy PoC)

**Goal**: 抽取 `motion-prompt` 動態規格與緩動預設整合至 `clinic-visual-batch` 技能庫提升 3 幕解說卡品質；於沙盒環境評估 `FreedomIntelligence/BodyVista` 3D 模型檔案體積與醫美專科精細度，並完成 3D 前端組件架構規劃與 PageIndex 關聯設計。
**Status**: Complete (commit 驗收完成：motion-prompt 字典整合、BodyVista 專科 PoC 與 3D 前端架構設計完成，Tester Hermes 獨立驗收 6/6 PASS)
**Depends on**: Phase 30（場景引擎）、Phase 31（由推理樹自動生成動畫草稿）、Phase 40（1-400 全景索引）
**Requirements**: P41-MOTION-PROMPT, P41-BODYVISTA-POC, P41-ANATOMY-ROADMAP
**Plans**: 3 plans
Plans:
- [x] 41-01-PLAN.md — motion-prompt 動態規格字典與緩動預設模組整合至 clinic-visual-batch（Wave 1）
- [x] 41-02-PLAN.md — FreedomIntelligence/BodyVista 沙盒概念驗證（PoC）與專科精細度評估（Wave 2）
- [x] 41-03-PLAN.md — 3D 臨床解剖檢視器前端組件架構與 PageIndex 關聯設計（Wave 3）

### Phase 44: 次世代生動向量視覺引擎全面升級 (Next-Gen Dynamic Vector Visual Engine)

**Goal**: 在資料庫零改動、398 筆已發布 Typed IR 零搬遷的前提下，升級 `visual_engine.js` 純函式確定性繪圖引擎，實裝 `ClinicMotion` 物理動態庫（非線性緩動、果凍回彈、呼吸微律動）、升級 11 大專科藍圖（2.5D 半透明體積漸層、高光掃過、深層環境陰影與同心圓漣漪）、對照場景顫動與修復時間軸金色粒子綻放演繹，使全庫 398 部動畫立竿見影變得生動活潑。
**Status**: Complete
**Depends on**: Phase 30（場景引擎）、Phase 41（motion-prompt 動態字典）
**Requirements**: P44-CLINIC-MOTION, P44-VOLUMETRIC-SHADING, P44-BREATHING-PULSE, P44-PARTICLE-BURST
**Plans**: 3 plans
Plans:
- [x] 44-01-PLAN.md — ClinicMotion 物理動態數學庫實裝（緩動、果凍回彈、呼吸微律動、漣漪）
- [x] 44-02-PLAN.md — 11 大專科藍圖 2.5D 光影、體積漸層與活體微環境全面升級
- [x] 44-03-PLAN.md — 對照場景震顫、修復時間軸金色粒子綻放與 Playwright 確定性全套驗收

### Phase 43: 自動化動態解說動畫影片佇列 (Automated Explainer Video Queue)

**Goal**: 將資料庫中已核准之 398 筆 24 秒醫學向量動畫資產轉化為院所實體多媒體與社群短影音素材，支援離線自動批次渲染為 1080p H.264 MP4（16:9 電視看板與 9:16 Reels/LINE 豎屏雙規格）、SHA-256 增量快取與夜間離峰排程整合。
**Status**: Complete
**Depends on**: Phase 30（場景引擎與 MP4 匯出原型）、Phase 39/40（1-400 全景資產）
**Requirements**: P43-VIDEO-QUEUE, P43-DUAL-ASPECT, P43-NIGHTLY-INTEGRATION, P43-ADMIN-SERVE
**Plans**: 3 plans
Plans:
- [x] 43-01-PLAN.md — 影片佇列引擎實作、直接讀取資料庫 IR 渲染與雙尺寸支援（Wave 1）
- [x] 43-02-PLAN.md — 夜間批次離峰排程整合、增量快取跳過與 CLI 工具（Wave 2）
- [x] 43-03-PLAN.md — 管理端 API、Web 後台全景矩陣影片狀態與下載預覽（Wave 3）

### Phase 45: 3D 臨床解剖 WebGL 檢視組件實裝 (3D Clinical Anatomy WebGL Viewer Component)

**Goal**: 實裝輕量化原生 Web Component `<clinic-anatomy-viewer>`，支援 Three.js WebGL 3D 臨床解剖渲染、PageIndex 臨床推理樹關聯契約（`anatomy_metadata`）、步驟事件聯動（`anatomy:focus-step` 平滑運鏡與層次高亮）、2D 向量動畫確定性降級防線（`visual_engine.js`）、嚴格醫療法規防禦（零價格洩漏 `deep_mask_prices`、法定體質差異免責聲明、台灣繁體醫學術語）與 100% 離線本地自託管。並透過 herdr 調度待命中的獨立 Agent Hermes (wA:p3) 進行獨立驗證。
**Status**: Complete
**Depends on**: Phase 41（3D 解剖探索與架構規格）、Phase 44（次世代生動向量視覺引擎）
**Requirements**: P45-ANATOMY-VIEWER, P45-PAGEINDEX-LINKAGE, P45-2D-FALLBACK, P45-LEGAL-GUARDRAILS, P45-HERMES-VERIFY
**Plans**: 3 plans
Plans:
- [x] 45-01-PLAN.md — 3D 解剖資產配置與 `<clinic-anatomy-viewer>` Web Component 核心渲染器實裝
- [x] 45-02-PLAN.md — PageIndex 臨床推理樹關聯契約、事件匯流排與法規防線
- [x] 45-03-PLAN.md — 前端 Web 整合、2D 確定性降級防線與 Hermes 獨立測試驗收

### Phase 46: 系統衛生、安全加固與回歸修復 (System Hygiene, Security Hardening & Regression Recovery)

**Goal**: 依據 `hydrogenimprovement.md` 之全維度體檢報告，修復 P0 測試回歸（DOM 安全與批次錯誤統計連坐）、補齊正式資料庫 `sync_logs` 表結構、收緊 API CORS 與常數時間金鑰認證、解除上傳端點事件迴圈阻塞、補齊 `pyproject.toml` 等基礎設施，並透過 herdr 協同調度獨立 Agent Hermes (`wA:p3`) 進行端到端獨立測試驗收。
**Status**: Complete（46-01~46-03 全部實作完成）
**Depends on**: Phase 43（影片佇列）、Phase 45（3D 解剖檢視組件）
**Requirements**: P46-P0-REGRESSION-FIX, P46-SECURITY-HARDENING, P46-ENGINEERING-INFRA, P46-HERMES-VERIFY
**Plans**: 3 plans
Plans:
- [x] 46-01-PLAN.md — P0 回歸修復、安全 DOM 重構與資料庫結構同步（Wave 1）
- [x] 46-02-PLAN.md — P0/P1 API 安全防禦加固、非同步事件迴圈解鎖與背景渲染護欄（Wave 2）
- [x] 46-03-PLAN.md — P1 工程基礎設施補齊、Systemd 路徑修復與 Herdr Hermes 獨立驗收（Wave 3）

### Phase 47: 架構重構、效能優化與離線韌性 (Architecture Refactoring, Performance & Offline Resilience)

**Goal**: 承接 `hydrogenimprovement.md` 剩餘之 P2/P3 項目，完成搜尋 `LIKE` 跳脫、`llm_client.py` 連線池、高複雜度單體拆分（`admin.py` / `runner.py` / `autodraft.py`）、管理後台 CSS 離線化、資料庫遷移統一器與 `AGENTS.md` 瘦身，並透過 herdr 指派獨立 Agent Hermes (`wA:p3`) 擔任 Tester 向 `agy` 回報驗收結果。
**Status**: Planned
**Depends on**: Phase 46（系統衛生、安全加固與回歸修復）
**Requirements**: P47-ESCAPE-LIKE, P47-LLM-CLIENT, P47-SAFETY-PERF, P47-ADMIN-SPLIT, P47-RUNNER-PIPELINE, P47-AUTODRAFT-REFACTOR, P47-OFFLINE-CSS, P47-MIGRATION-UNIFY, P47-DOCS-SLIM, P47-HERMES-VERIFY
**Plans**: 3 plans
Plans:
- [x] 47-01-PLAN.md — 搜尋 LIKE 跳脫、llm_client 連線池與正則預編譯（Wave 1）
- [x] 47-02-PLAN.md — admin.py 子套件拆分、runner.py 管線化與 autodraft.py 拆解（Wave 2）
- [x] 47-03-PLAN.md — 前端 CSS 離線化、統一遷移器、文件瘦身與 Herdr Hermes 獨立驗收（Wave 3）

### Phase 48: 診斷碼高頻統計、每日網路趨勢與衛教覆蓋率檢查 (ICD-10 Stats, Daily Trend & Gap Checker)

**Goal**: 建立「診所高頻診斷碼 + 每日網路最新醫療討論主題」與一般醫學衛教庫的自動對齊閉環：於 `src/soap/icd10_stats.py` 實作 ICD-10 診斷碼擷取、頻率排行與 `nhi_catalog_1_400` 對齊；於 `src/batch/gap_checker.py` 實作每日趨勢與衛教對話覆蓋度盤點（`covered` / `partial` / `uncovered`），將缺漏題單透過 `faq_writer.upsert_faqs()` 送入「📝 待審衛教草稿簽核」待審隊列，並透過 herdr 指派獨立 Agent Hermes (`wA:p3`) 擔任 Tester 驗證計畫與基線。
**Status**: Executed（48-01~48-02 實作完成，交付 Hermes 獨立驗收）
**Depends on**: Phase 47（架構重構與 `runner.py` 管線化）, Phase 35/40（ICD-10 與健保 1–400 目錄）, Phase 15/20（SOAP 提煉與衛教簽核流）
**Requirements**: P48-ICD10-STATS, P48-TREND-GAP-CHECKER, P48-PENDING-QUEUE-WIRE, P48-HERMES-TESTER
**Plans**: 2 plans
Plans:
- [x] 48-01-PLAN.md — `src/soap/icd10_stats.py`：ICD-10 擷取、高頻排行與 `nhi_catalog_1_400` 對齊（Wave 1）
- [x] 48-02-PLAN.md — `src/batch/gap_checker.py`：每日趨勢與覆蓋率盤點（covered/partial/uncovered）及待審佇列串接（Wave 2）

### Phase 50: 診所官網療程原理與手術步驟提煉（去診所名稱化）(Clinic Website Procedure & Step Distillation)

**Goal**: 升級外部診所官網爬蟲與臨床決策推理樹提煉管線：優先抓取官網療程／衛教子頁（排除 `commonhealth.com.tw` 等目錄站），僅針對具備「實際醫療療程或手術操作之原理與步驟」的內容進行提煉；無實質療程內容直接略過不產出空殼樹，並全面去除個別診所名稱（標題為純疾病／療程名稱，內文與 FAQ 皆不得出現診所名），並指派 Hermes 擔任獨立 Tester 驗收。
**Status**: Complete
**Depends on**: Phase 38（網站爬蟲與提煉管線）
**Requirements**: P50-PROCEDURE-GATE, P50-DECLINIC-NAME, P50-SUBPAGE-CRAWL, P50-CLEANUP-SEED, P50-UNIT-TESTS, P50-HERMES-TESTER
**Plans**: 2 plans
Plans:
- [x] 50-01-PLAN.md — 療程／手術原理步驟前置篩選、去診所名稱化與官網子頁探索（Wave 1）
- [x] 50-02-PLAN.md — 既有測試資料清理、單元整合測試與 Hermes 獨立驗收（Wave 2）

### Phase 51: NHI400 衛教圖解解剖器官精準映射與零錯配防線 (NHI400 Anatomy Alignment & Audit Gate)

**Goal**: 消除 `nhi400_manifest.json`（200 筆）全數 122 筆解剖錯配（包含 `D384` 口腔念珠菌症、`D385` 小唾液腺黏液囊腫、`respiratory_mucosa` 誤配各專科、以及非視網膜眼科疾病誤配 `ophthalmic_retina`），於 `blueprints.py` / `visual_engine.js` 補齊細分器官繪圖支援，建立 `audit_manifest_anatomy.py --strict` 閘門與回歸測試，並指派 Hermes 擔任獨立 Tester & Checker 驗收。
**Status**: Complete
**Depends on**: Phase 40（NHI400 清單）、Phase 49（視覺引擎升級）
**Requirements**: P51-ORGAN-ROUTING, P51-ORAL-ANTERIOR-EYE, P51-MANIFEST-REBUILD, P51-AUDIT-GATE, P51-UNIT-TESTS, P51-HERMES-CHECKER
**Plans**: 2 plans
Plans:
- [x] 51-01-PLAN.md — 細分器官繪圖支援、`build_nhi400_manifest.py` 精準映射與清單重建（Wave 1）
- [x] 51-02-PLAN.md — `audit_manifest_anatomy.py --strict` 閘門、回歸測試與 Hermes 獨立 Tester/Checker 驗收（Wave 2）

### Phase 52: 全庫 398 筆衛教圖解深度稽核與渲染層錯配根治 (Deep Visual Anatomy Verification & Renderer Alignment)

**Goal**: 針對 `clinic.db` 全數 398 筆 `visual_assets` 建立雙層深度稽核（語意器官映射 + `visual_engine.js` `pmPickAnatomyDrawer()` 實際派發），修正跨器官誤命中（如 `nhi-w266-n48-1` 龜頭包皮炎誤配 `dental_oral`）與截斷標籤退化為單顆臼齒蛀牙圖示之問題，將 `visual_engine.js` 雜湊納入 `video_queue.py` 快取鍵，並由 Hermes 擔任 PlanChecker 與獨立 Tester 驗收。
**Status**: Complete
**Depends on**: Phase 51（NHI400 解剖映射對齊）
**Requirements**: P52-DB-DEEP-AUDIT, P52-FIX-CROSS-ORGAN, P52-DRAWER-ROUTING, P52-CACHE-ENGINE-SALT, P52-BROWSER-DRAWER-TEST, P52-HERMES-TESTER
**Plans**: 2 plans
Plans:
- [x] 52-01-PLAN.md — 全庫 398 筆雙層深度稽核、跨器官誤命中修復與繪圖器分流補齊（Wave 1）
- [x] 52-02-PLAN.md — MP4 快取連動 `visual_engine.js` 雜湊、瀏覽器回歸測試與 Hermes 驗收（Wave 2）

### Phase 53: 雙軌混合衛教系統與 Local LLM 400 題結構化升級 (Dual-Track LLM Edu & Animation Upgrade)

**Goal**: 結合 Local LLM（`Ornith-1.5-35B-Q5_K_M`）產出 7 段結構化衛教知識（`edu_json`）與雙軌呈現：軌道 A 新增 `care_redflag` 藍圖並將 3 幕動畫專病化（病理機轉與成因 → 病症／處置對照 → 衛教行動與急診紅旗）；軌道 B 於既有前端展開完整 7 段圖文衛教並新增獨立可分享／可列印頁面 `/edu/{topic_key}`。全過程強制鎖定 Phase 52 已核定之 `organ_system` 與 `anatomy_target`。
**Status**: Complete
**Depends on**: Phase 52（全庫 398 筆衛教圖解深度稽核與渲染層錯配根治）
**Requirements**: P53-CARE-REDFLAG-BP, P53-EDU-SCHEMA-LLM, P53-PILOT-10, P53-DUAL-WEB-EDU, P53-BATCH-400, P53-HERMES-VERIFIED
**Plans**: 4 plans
Plans:
- [x] 53-01-PLAN.md — 新增 `care_redflag` 藍圖、`blueprints.py`/`ir.py` 與 `visual_engine.js` 渲染器支援（Wave 1）
- [x] 53-02-PLAN.md — `visual_assets.edu_json` 擴充、7 段結構化 Schema 與 Local LLM 生成器＋10 筆代表題試跑（Wave 2）
- [x] 53-03-PLAN.md — 雙軌前端 UI（`index.html`/`consult.html` 展開面板）與獨立可列印分享頁 `/edu/{topic_key}`（Wave 3）
- [x] 53-04-PLAN.md — 全庫 398～400 筆斷點續跑批次生成、重點主題 MP4 重渲與 Hermes 獨立驗收（Wave 4，全庫 398/398 筆 `edu_json` 與 `care_redflag` 已全數完成）

### Phase 54: 每日權威醫學新知自動巡檢與待審提案管線 (Daily Authoritative Medical Refresh & Review Pipeline)

**Goal**: 針對已發布的 1,081 筆 FAQ、88 棵推理樹與 397 支衛教動畫，建立每日自動網上巡檢機制：嚴格限定官方與學術白名單來源（衛福部/CDC/TFDA/NHI/PubMed/醫學中心），先由本機 LLM 比對是否出現「實質新指引、禁忌症或藥品警訊」；僅有實質異動時才生成 `pending` 改版提案（`knowledge_refresh_proposals`），經醫師於管理後台檢視 Diff 與來源後一鍵核准，方透過唯一權威寫入路徑（`upsert_faqs` / `upsert_trees` / `edu_json` + `build_upgraded_ir`）生效並保留醫師自填筆記與 Phase 52 解剖鎖定。
**Status**: Complete
**Depends on**: Phase 53（雙軌結構化衛教系統）
**Requirements**: P54-WHITELIST-FETCH, P54-DIFF-DETECTOR, P54-DAILY-SCHEDULER, P54-ADMIN-DIFF-APPROVE, P54-HERMES-VERIFIED
**Plans**: 4 plans
Plans:
- [x] 54-01-PLAN.md — `knowledge_refresh_proposals`/`knowledge_refresh_log` 資料表與權威醫學白名單採集器（Wave 1）
- [x] 54-02-PLAN.md — 本機 LLM 實質差異比對器、合規防護與每日輪巡排程腳本（Wave 2）
- [x] 54-03-PLAN.md — 管理後台 `/api/v1/admin/refresh/*` Diff 簽核 API（含權威寫入連動）與 UI 面板（Wave 3）
- [x] 54-04-PLAN.md — 單元/API 整合測試、實機 `--dry-run` 巡檢與 Hermes 獨立 Tester 驗收（Wave 4）

### Phase 55: 夜間 FAQ 自動生成與動畫管線強化 (Nightly FAQ & Visual Pipeline Hardening)

**Goal**: 解決夜間批次 `patient_prefill` 被 `--max-faq-topics 5` 卡住導致 80 主題積壓、FAQ 合規驗證失敗未重試直接退件、夜間缺乏 `visual_autodraft` 自動草擬動畫階段、`video_render` 缺乏單次渲染上限防護，以及 `run_daily_knowledge_refresh.py` 官方 RSS `404`/`ParseError` 靜默失敗（`RSS=0`）等五大問題；並由 Herdr Hermes 擔任 PlanChecker 與獨立 Tester 驗收。
**Status**: Complete
**Depends on**: Phase 54（每日權威醫學新知自動巡檢）
**Requirements**: P55-PREFILL-CAP, P55-FAQ-RETRY, P55-VIDEO-LIMIT, P55-VISUAL-AUTODRAFT, P55-RSS-FIX, P55-TESTS, P55-HERMES-VERIFIED
**Plans**: 3 plans
Plans:
- [x] 55-01-PLAN.md — 拆開 `--max-prefill-topics`、FAQ 驗證失敗帶原因單次重試與 `--video-render-limit` 防護（Wave 1）
- [x] 55-02-PLAN.md — 夜間 `visual_autodraft` 自動草擬階段與官方 RSS URL／錯誤日誌修復（Wave 2）
- [x] 55-03-PLAN.md — Phase 55 單元／整合測試、`--dry-run` 預檢與 Herdr Hermes 獨立 Tester 驗收（Wave 3）

### Phase 56: 最佳組合拳 — Typed IR / 3D × Ornith-1.5-35B × raea 混合影片管線 (Hybrid Video & 3D Pipeline)

**Goal**: 建立三層分工的混合影片管線：解剖與病理核心維持 `clinicbrain` Typed IR + `visual_engine.js`（或 Phase 41 經 `dequantize` 處理之 BodyVista 3D GLB）；內容決策層由本機 `Ornith-1.5-35B`（`enable_thinking: false`）產出結構化合規 JSON（`ReelScript`）並具備確定性離線降級；合成與品管層由 `raea` 固定模板（`reel_template.tsx` / `anatomy_3d_template.tsx`）高速 GPU 渲染並強制通過 `raea check` 安全區、響度（`-14 LUFS`）與 `--quality master` 驗收；並由 Hermes 擔任 PlanChecker 與獨立 Tester 驗收。
**Status**: Complete
**Depends on**: Phase 55（夜間 FAQ 自動生成與動畫管線強化）
**Requirements**: P56-ORNITH-SCRIPT-SCHEMA, P56-ORNITH-LLM-CLIENT, P56-COMPLIANCE-FALLBACK, P56-RAEA-REEL-TEMPLATE, P56-RAEA-3D-TEMPLATE, P56-RAEA-CHECK-GATE, P56-GLB-DEQUANTIZE, P56-UNIT-TESTS, P56-E2E-RENDER-VERIFY, P56-HERMES-VERIFIED
**Plans**: 3 plans
Plans:
- [x] 56-01-PLAN.md — `Ornith-1.5-35B` 結構化短影音腳本生成器（`ReelScript` Schema、合規檢核與確定性降級）（Wave 1）
- [x] 56-02-PLAN.md — `raea` 2D/3D 固定模板納編、`raea_pipeline.py`（GLB 解量化、`raea check` 閘門）與批次 CLI（Wave 2）
- [x] 56-03-PLAN.md — 單元／整合測試、實機端到端渲染驗證與 Hermes 獨立 Tester 驗收（Wave 3）

### Phase 57: 動畫藍圖分類、黃金標準與旁白 A/B 測試 (Visual Blueprint Classification, Golden Set & Narration A/B)

**Goal:** 先以醫師標註的黃金標準集量化現行分類基線，再以 LLM 分類（含「其他」選項與證據片段）取代健保批次寫死的第一幕模板，最後加入 TTS 旁白與理解題並設計 A/B 測試；渲染層是否遷移只做評估。
**Evidence:** 2026-11-27 實測：399 筆資產中健保批次 314 筆第一幕皆為 `pathology_mechanism`，原因是 `generate_nhi200_visual_batch.py` 的 prompt 寫死該藍圖；推理樹來源 72 筆僅 1 筆兜底；47 棵推理樹無動畫。
**Depends on:** Phase 56
**Requirements:** P57-MAPPING, P57-GOLDEN-BASELINE, P57-LLM-CLASSIFIER, P57-OTHER-OPTION, P57-EVIDENCE-SPAN, P57-TTS-NARRATION, P57-COMPREHENSION-QUIZ, P57-AB-DESIGN, P57-RENDER-EVAL
**Plans:** 4 plans (4 waves)

Plans:
- [x] 57-01-PLAN.md — 對應對帳、黃金標準集模板與現況基線（Wave 1）
- [ ] 57-02-PLAN.md — LLM 分類含「其他」、證據片段、健保批次改接與準確率量測（Wave 2，需醫師標註）
- [ ] 57-03-PLAN.md — TTS 旁白、理解題與 A/B 設計（Wave 3，曝光需核准）
- [ ] 57-04-PLAN.md — 渲染層遷移評估報告（Wave 4，不實作；待 57-03）


### Phase 64: 閉環自我進化網路搜尋與夜間管線整合 (Closed-Loop Self-Evolving Web Discovery & Nightly Integration)

**Goal:** 將目前單向的「網路搜尋 → 生成 → 人工簽核」管線改為閉環：以 sitemap 每日固定切片持續發現診所網站、以簽核/拒絕結果作為候選排序訊號、以未命中查詢與缺口檢查排定 FAQ 主題、把網路發現接進夜間鏈並共用時間預算、樹簽核後事件驅動渲染動畫、在 prompt 階段降低 `insufficient_evidence` 與 `dosage_or_prescription` 無效生成，並提供每日漏斗報表與連續兩晚為 0 的告警。所有生成內容仍須醫師簽核，不得自動核准；`ground truth` 維持唯讀。
**Evidence:** 2026-12-04 調查：`web_research_cache` 僅 24 筆、`web_upload` 最後新增於 2026-10-28、候選池 7,202 間，每次 `limit: 10`、每週僅跑週三/週日；夜間批次 12/03 `faq_topics_planned=0`、`gap_checked=0`、`trees_planned=0`，12/04 `prefill_generated=2`（即目前待簽核 FAQ 的 2 筆）；`videos_skipped=398` 為快取跳過，無新樹故無動畫。
**Depends on:** Phase 63
**Requirements:** P64-SITEMAP-DISCOVERY, P64-DAILY-SLICE, P64-SIGNAL-RANKING, P64-DEMAND-TOPICS, P64-EVENT-RENDER, P64-NIGHTLY-CHAIN, P64-PROMPT-GUARD, P64-FUNNEL-REPORT, P64-AGY-EXECUTOR, P64-HERMES-VERIFIED
**Plans:** 5 plans

Plans:
- [ ] 64-01-PLAN.md — 每日切片 sitemap 發現器與 `web_research_cache` 候選去重（Wave 1）
- [ ] 64-02-PLAN.md — 審核結果標籤與候選排序權重（Wave 2）
- [ ] 64-03-PLAN.md — 需求驅動主題排序、夜間鏈整合與共用時間預算（Wave 3）
- [ ] 64-04-PLAN.md — 事件驅動渲染、prompt 前置限制與每日漏斗報表告警（Wave 4）
- [ ] 64-05-PLAN.md — 核准後切換決策與 Hermes 獨立驗收 UAT（Wave 5，agy 負責執行 01–04）

### Phase 65: 網路提煉品質修復：推理樹閘門、同義問題去重與計數對帳 (Web Distillation Quality: Tree Gate, Dedup & Count Reconciliation)

**Goal:** 修復網路提煉路徑的三個缺口：(1) 推理樹為 0 的閘門與錯誤遮蔽，讓失敗原因可被看見並可被測試；(2) 入庫前對同義問題去重，避免審核者重複審同一主題；(3) 計數改以資料庫列數差與每列來源紀錄對帳，消除 37 vs 36 的口徑差異。所有寫入仍經 `upsert_faqs` / `upsert_trees`，全程 `pending`，不得自動核准。
**Evidence:** 2026-12-04 試跑（排除後候選池）：12 頁、36 筆新 FAQ（日誌加總 37）、推理樹 0 棵；診斷：`dc/1`、`dc/8` 的 `trees_attempted=0`，錯誤 `skipped_no_procedure`；`dc/3` 重跑 `inserted=6, updated=1`，實際列數增加 6。
**Depends on:** Phase 64
**Requirements:** P65-TREE-GATE-VISIBLE, P65-TREE-GATE-POLICY, P65-ERROR-PERSIST, P65-SEMANTIC-DEDUP, P65-COUNT-RECONCILE, P65-PROVENANCE, P65-UAT-REPLICA, P65-HERMES-VERIFIED
**Plans:** 4 plans

Plans:
- [ ] 65-01-PLAN.md — 推理樹閘門可觀測化與政策修正（Wave 1）
- [ ] 65-02-PLAN.md — 入庫前同義問題去重（Wave 2）
- [ ] 65-03-PLAN.md — 計數對帳與每列來源紀錄（Wave 3）
- [ ] 65-04-PLAN.md — 副本端到端驗收與 Hermes UAT（Wave 4）

### Phase 66: 正式庫建表審核與遷移（Prod Schema Review & Migration）

**Goal:** 唯讀盤點正式庫與 schema 差異，於副本演練遷移，經使用者核准後才套用。
**Depends on:** Phase 65
**Status:** 待核准（見 `.planning/phases/66-prod-schema-review-and-migration/66-PLAN.md`）

### Phase 67: 療程頁來源規劃（Procedure Page Sourcing）

**Goal:** 以療程頁取代目錄頁作為 FAQ 與推理樹來源；先決定來源策略（平台通用 / 診所官網 / 併行）。
**Depends on:** Phase 66
**Status:** 規劃中（見 `.planning/phases/67-procedure-page-sourcing/67-PLAN.md`）

### Phase 68: 醫師審核流程（Physician Review Workflow）

**Goal:** 為醫師審核加入審核紀錄（審核者、時間、原因）與分批列出，讓待審內容可被有效且可追溯地處理。
**Depends on:** Phase 66
**Plans:** 2 plans

Plans:
- [ ] 68-01-PLAN.md — 審核紀錄表與必填參數（Wave 1）
- [ ] 68-02-PLAN.md — 分批列出與來源篩選（Wave 2）

### Phase 69: 網頁駁回必填原因（Web Reject Reason Required）

**Goal:** 網頁單筆與批次駁回都必須填寫原因，後端同步拒絕沒有原因的駁回。
**Depends on:** Phase 68
**Status:** 規劃中（見 `.planning/phases/69-web-reject-reason/69-PLAN.md`）

### Phase 72: 動畫引擎第二、三場景改版與皮節版型（Visual Engine Scene 2/3 Refresh）

**Goal:** 第二場景以文字卡＋固定圖庫圖示取代綠點陣、第三場景加入就醫警訊卡與各階段說明、新增 `nerve_pathway` 版型供帶狀皰疹等神經沿線疾病使用，並讓動畫審核頁的駁回必填原因。
**Depends on:** Phase 71
**Status:** 完成並上線（2026-12-16）。squash 合併為單一 commit `50154fd` 以只觸發一次全站重渲染；UAT PASS（`72-UAT.md` 第四、五節）。
**驗收摘要**
- 回歸 285 passed，僅餘既有失敗 `test_approved_only_100_percent_clean`；瀏覽器測試 30 passed。
- 15 個既有 blueprint 與 `8d41eea` 繪製結果逐字相同，約 400 張既有卡片不受影響；`nerve_pathway` 為純增量。
- `refresh_video_cache_salt.py --apply` 已執行：406 份 meta 更新 3、保留 4（含新功能參數）、399 本就過期；備份 `backups/meta-20261216T1840Z/`。
- `prefect.yaml` 的 `video_render_limit` 暫時由 10 提高到 30（commit `b74490a`）。

**未結待辦**
- [ ] 403 支影片重渲染完成（`data/videos` 無過期 meta）後，把 `video_render_limit` 調回 10。

### Phase 73: 補 Phase 72 的瀏覽器測試缺口（Visual Engine Browser Test Gap）

**Goal:** Phase 72 PLAN §3 要求的文字卡、警訊卡、`nerve_pathway` 繪製測試未交付，改以自動化測試補上，讓這三項日後能被 CI 擋下。
**Depends on:** Phase 72
**Status:** 完成並上線（2026-12-16，`origin/main`=`564b4bb`）。UAT PASS（`73-UAT.md`）。
**驗收摘要**
- 新增 `tests/test_visual_engine_phase72_browser.py`（4 項），回歸由 285 增為 289 passed。
- 第一輪 T1 的圖示斷言為恆真（統計整張 SVG 可見圖形），第二輪 `bfd5bab` 改為精確比對 `iconPath` 的 `d` 值並加反向保護；Claude 以變異測試證實斷言非恆真。
- T3 以 `rect[data-subtitle="1"]` 守住 72-UAT 發現、`778516a` 修正的紅框壓字幕瑕疵。
- 全程未改動 `src/`。

**未結待辦**
- [ ] T4 記錄的現況：`timeline` 誤傳未知參數（如 `steps`）會靜默落回預設里程碑，不報錯。是否改為拒絕未知參數待使用者決定。

### Phase 74: FAQ 管線零產出修復（FAQ Pipeline Stage Order & Dead Merge Path）

**Goal:** 夜間批次連日 `faq_inserted: 0`。修復 gap 檢查找到的未覆蓋主題無法進入 FAQ 規劃的三個缺陷。
**Depends on:** Phase 73
**Status:** 完成並上線（2026-12-17，`origin/main`=`aa037ce`）。UAT PASS（`74-UAT.md`，程式面）。
**修復內容**
- 缺陷 B（死碼）：`GapCheckReport` 新增 `uncovered_topics`，`_stage_gap_check` 寫入 `ctx.gap_uncovered_topics`（先前全專案只有讀取、無人寫入）。
- 缺陷 A（階段順序）：`plan_faq` 第 3 階段看不到 `gap_check` 第 9 階段結果。改為跨輪持久化至 `cfg.snapshot_dir/gap_uncovered_topics.json`，下一輪讀取。
- 合併來源解耦：`cache_misses` 維持綁 `enable_web_discovery`；`gap_uncovered_topics` 改綁 `enable_gap_check`。
- 驗證：Claude 以隔離 worktree 比對修正前基準 `e02bda2`（45 failed）與 HEAD `fa6698a`（45 failed），**新增 0 項**。

**刻意取代的舊設計決定**
- `test_stage_plan_faq_wires_merge_only_when_web_discovery_enabled` 鎖定「合併只在 web_discovery 啟用時發生」，與本 phase 目標牴觸，經 planner 裁示取代並改名，SUMMARY／UAT 均有記錄。

**未結待辦（FAQ 仍不會產出）**
- [ ] `faq_cache` 200 筆 pending 為**空殼**（40 主題 × 5 題，answer 全為佔位文字），佔滿 `max_pending=200` 形成自鎖：
      空殼卡住 FAQ 生成，自己也等不到答案。
- [ ] 待查：佔位文字稱「請由本地模型自動補齊」，該自動補答案步驟為何未執行。
