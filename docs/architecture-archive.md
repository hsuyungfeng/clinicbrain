# clinicbrain 架構與歷史里程碑歸檔

> 本檔由 `AGENTS.md` 拆離，保留歷史 Phase 模組規範、完整目錄明細與已交付里程碑紀錄。

### 2.9+ 歷史 Phase 模組規範（Phase 08–46）

Phase 08 起之詳細模組規範（一般諮詢、夜間批次、SOAP 提煉、Web 管理介面、視覺解說卡與影片管線等）已歸檔至 [`docs/architecture/phase-history.md`](docs/architecture/phase-history.md)。

---


---

## 4. 目錄結構

* `src/api/`：FastAPI 服務層（`app.py`, `config.py`, `dependencies.py`, `models/`, `routes/`, `security.py`, `access_log_filter.py`）
  * `src/api/access_log_filter.py`：uvicorn 存取日誌路徑過濾器（防止一般諮詢問句與 IP 洩漏）
  * `src/api/models/general.py`：一般醫療諮詢請求與回應 Pydantic 資料模型
  * `src/api/models/soap.py`：SOAP 紀錄推播與醫師檢索 Pydantic 資料模型
  * `src/api/models/cache_stats.py`：快取統計回應 Pydantic 資料模型
  * `src/api/security.py`：認證組態單一檢查函式與安全防護定義
  * `src/api/routes/general.py`：一般醫療諮詢匿名對外端點（僅 POST，掛載 AnonymousRoute）
  * `src/api/routes/soap.py`：SOAP 接收與專屬醫師檢索 API 路由端點（需管理者金鑰）
  * `src/api/routes/query.py`：自然語言查詢與多診所動態路由端點
  * `src/api/routes/cache_stats.py`：快取命中統計查詢端點（需管理者金鑰）
  * `src/api/routes/sync.py`：doctor-toolbox.com 官方雙向同步契約端點
  * `src/api/routes/health.py`：系統與資料庫健康檢查端點
* `src/batch/`：夜間批次排程與生成核心模組（`runner.py`, `run_log.py`, `topic_sources.py`, `faq_generator.py`, `tree_rebuild.py`）
  * `src/batch/patient_prefill_plan.py`：夜間批次階段 8 預生成意圖規劃、24 小時新鮮度與簽章比對純函式
  * `src/batch/patient_prefill.py`：夜間批次階段 8 主體醫學資訊預生成與唯一權威寫入管線
* `src/soap/`：SOAP 紀錄處理核心模組（`section_parser.py`, `deid.py`, `soap_writer.py`）
* `src/general/`：一般醫療諮詢核心業務模組（`__init__.py`, `disclaimer.py`, `red_flags.py`, `consult.py`）
  * `src/general/answer_compose.py`：病人端三段式回答組裝純函式、句界截斷與警訊句保護
  * `src/general/patient_compose.py`：病人諮詢已核准資料（診所與一般）組稿、層級標示與確定性降級
  * `src/general/patient_clinic.py`：病人諮詢伺服器固定單一診所設定安全驗證函式（純 SELECT，Fail-Closed）
  * `src/general/consult_jobs.py`：病人非同步諮詢作業登錄與管理模組（純記憶體 registry、TTL 讀後即刪）
* `src/db/clinic_schema.sql`：完整資料庫 schema，唯一權威來源（僅表結構，資料種子交給對應 Python 模組）
* `src/query/faq_shortcut.py`：高信心 FAQ 短路判定與五維風險特徵比對純函式
* `src/query/cache_stats.py`：匿名快取命中統計寫入與彙總函式（白名單過濾）
* `src/pageindex/faq_review.py`：FAQ 審核閘門狀態管理、四層驗證與可見性 SQL 產生器
* `src/pageindex/db_writer.py`：`page_index_trees` 的唯一 UPSERT 寫入與過期標記邏輯
* `src/pageindex/seed_trees.py`：PageIndex 樹的手寫種子內容（`source_type='manual'`）
* `src/pageindex/seed_clinic_info.py`：`clinic_info` 種子資料的唯一權威來源
* `src/pageindex/prompt_template.py`：LLM 生成臨床推理樹的 prompt 組裝 + 輸出驗證
* `src/pageindex/llm_client.py`：本地 LLM（llama-server）呼叫 adapter
* `src/pageindex/llm_lock.py`：跨執行緒共用生成鎖（`GENERATION_LOCK`）與夜間批次排程互斥探測模組
* `src/pageindex/faq_writer.py`：`faq_cache` 的唯一 UPSERT 寫入邏輯
* `src/pageindex/faq_conflicts.py`：相近診所問答衝突檢索模組（支援 visible_faq_sql 與唯讀模式）
* `src/ingestion/`：文件擷取管線（`extract_text.py`/`convert_chinese.py`/`generate_faq.py`）
  * `src/ingestion/medical_safety.py`：醫療合規安全驗證器（劑量/處方建議攔截 DX-1~6、就醫警訊收尾句檢驗）
  * `src/ingestion/markdown_convert.py`：markitdown 檔案轉 Markdown 前處理器（僅本機、無外掛、無外部 LLM、濾除內嵌圖片、檔頭檢查）
  * `src/ingestion/ocr_draft.py`：手動單張圖片 OCR 草稿模組（本機 Tesseract，絕不入庫）
* `data/batch/faq_seeds.json`：夜間批次 FAQ 與樹主題繁體中文種子清單（含一般疾病種子與標籤）
* `scripts/seed_database.py`：藥品/服務項目 CSV 匯入腳本，並呼叫 `seed_clinic_info`/`seed_sample_notes`
* `scripts/migrate_cache_stats.py`：`cache_stats` 資料表結構遷移腳本
* `scripts/migrate_faq_review_status.py`：`faq_cache.review_status` 審核欄位交易性遷移腳本
* `scripts/migrate_soap_schema.py`：`soap_records` 與 FTS5 觸發器單一來源 DDL 遷移腳本
* `scripts/migrate_faq_metadata.py`：`faq_cache.metadata` 欄位單一來源遷移腳本（`--confirm-prod-backup`、`--dry-run`）
* `scripts/distill_soap_faqs.py`：SOAP 衛教提煉批次 CLI（dry-run 唯讀）
* `src/pageindex/rag_ask.py`：管理端向 LLM 提問檢驗（僅用對外可見資料、紅旗／無資料不呼叫模型）
* `src/pageindex/batch_answer_job.py`：待審草稿背景批次補齊作業（單一作業、逐題 commit、LLM 離線中止、跨行程鎖）
* `src/batch/db_lock.py`：與夜間批次共用的 `<db>.nightly.lock` 非阻塞 flock 輔助函式
* `src/pageindex/answer_generator.py`：待審草稿 AI 輔助答案生成（本機 LLM、輸出端四層檢驗、樂觀鎖寫入）
* `src/soap/distiller.py`：SOAP 衛教提煉與草稿生成模組
* `scripts/run_nightly_batch.py`：夜間批次自動化排程 CLI 工具
* `scripts/review_faq.py`：醫師審核命令列互動工具（支援 list --topic、show 來源與相近診所 FAQ 檢視、approve、reject、reset 與 mark-regen 重生成標記）
* `scripts/mark_tree_regen.py`：臨床推理樹待重建手動標記工具
* `scripts/ocr_draft.py`：手動 OCR 草稿 CLI（單張圖片、固定警語、預設印到標準輸出）
* `scripts/run_stage1_ingestion.py`：文件擷取 Stage 1 端到端執行入口，僅寫入隔離測試複本
* `scripts/run_api_server.py`：FastAPI 服務啟動入口腳本（支援 CLI 參數）
* `scripts/probe_patient_thinking.py`：本地 LLM 思考關閉與解碼速率實機探測 CLI 腳本（需顯式核准 `--i-approve-live-probe`）
* `clinicbrain-api.service`：API 服務 systemd 配置範本
* `clinicbrain-nightly.service`：夜間批次 systemd 範本（**已停用，僅供歷史參考**；排程唯一擁有者為 Prefect 部署，見 `prefect.yaml`）
* `clinicbrain-nightly.timer`：夜間批次 systemd 定時器範本（**已停用**，未安裝；夜間、網路研究、每日知識更新皆由 Prefect 排程）
* `docs/nightly-batch.md`：夜間批次與審核營運維護手冊
* `docs/soap-ingestion.md`：臨床語音與 SOAP 紀錄推播與檢索操作手冊
* `tests/test_clinic_first_acceptance.py`：診所資料優先檢索量測驗收測試（設計題 G，支援 CLINICBRAIN_ACCEPT_DB 指向複本，驗證 38/40 短路率）
* `tests/test_phase12_acceptance.py`：Phase 12 一般疾病內容生成與審核端到端整合驗收測試
* `tests/test_medical_safety.py`：用藥劑量與處方建議、就醫警訊多層醫療合規安全驗證測試
* `tests/test_disease_seeds.py`：一般疾病種子清單結構、標籤與簽核門檻測試
* `tests/test_faq_regen.py`：駁回題目手動標記重生成生命週期與批次優先級測試
* `tests/test_query_disclaimer_field.py`：自然語言查詢免責宣告欄位與資料層級測試
* `tests/test_sync_general_validation.py`：官方雙向同步匯入 general FAQ 前置合規驗證測試
* `tests/test_faq_conflicts.py`：相近診所問答衝突檢索與覆蓋率純函式測試
* `tests/test_real_llm_batch.py`：DEBT-04 本地真機 LLM（Qwen 27B）夜間批次生成、推理樹重建與日誌隱私端到端實跑驗證測試（自動檢測 llama-server，離線則安全跳過）
* `tests/test_soap_writer.py`：SOAP 紀錄權威寫入與 FTS5 觸發器同步驗證測試
* `tests/test_soap_deid_parser.py`：SOAP S/O/A/P 切分、一般醫學特徵擷取與去識別化測試
* `tests/test_soap_api.py`：SOAP API 推播接收、醫師專屬檢索與嚴格權限隔離端到端測試
* `tests/test_soap_hardening.py`：SOAP 去識別化與 API 防護補強測試（中文緊鄰遮蔽、HMAC 金鑰 Fail-Closed、外部識別欄位夾帶個資、錯誤不洩漏、LIKE 跳脫）
* `tests/test_regen_observability.py`：DEBT-03 重生成可觀測性測試（`mark-regen --seed`、`list` 重生欄、settle 回報列 id）
* `tests/test_markdown_convert.py`：markitdown 轉換前處理器測試（選用依賴，未安裝時略過）
* `tests/test_ocr_draft.py`：手動 OCR 草稿工具測試（含「不得 import 資料庫模組」AST 把關）
* `src/scraper/service_detail.py`：服務詳細頁說明擷取與標題取名規則（純函式，不寫入資料庫）
* `src/scraper/timetable.py`：門診表（週次 × 星期）HTML 表格解析（純函式，僅輸出開診狀態，不含醫師）
* `data/scraper/sources.json`：網址擷取白名單（`www.nu-vendome.com` 的 `/location-detail/`、`/service/`、`/service-detail/`）
* `tests/test_service_detail.py`、`tests/test_timetable.py`、`tests/test_clinic_selector.py`、`tests/test_url_deps_resolver.py`：上述模組與診所管理相關測試
* `tests/test_patient_consult_latency.py`、`tests/test_answer_compose.py`、`tests/test_patient_compose.py`、`tests/test_consult_jobs.py`、`tests/test_patient_prefill_plan.py`、`tests/test_patient_prefill_batch.py`、`tests/test_patient_prefill_e2e.py`、`tests/test_probe_patient_thinking.py`、`tests/test_patient_clinic_scope.py`、`tests/test_patient_prefill_special_e2e.py`：Phase 28 病人端對話式諮詢、延遲修復、非同步作業、24 小時預生成與伺服器固定診所範圍測試
* `src/visual/`：一般醫學視覺解說卡核心模組（`__init__.py`, `ir.py`, `writer.py`, `review.py`, `generator.py`, `match.py`, `stats.py`, `blueprints.py`, `autodraft.py`）
  * `src/visual/autodraft.py`：由已核准臨床推理樹自動生成受約束視覺解說卡草稿模組（零預設範本文字污染、永不自動核准）
* `data/visual/skeletons/autologous-fat-grafting.json`：自體脂肪移植視覺解說卡固定場景骨架定義檔
* `scripts/migrate_visual_assets.py`：`visual_assets` 與 `visual_stats` 單一來源 DDL 遷移腳本（`--confirm-prod-backup`、`--dry-run`）
* `scripts/generate_visual_assets.py`：視覺解說卡本地 LLM 預生成 CLI 腳本（寫入狀態恆為 `pending`）
* `scripts/review_visual.py`：視覺解說卡醫師審核 CLI 工具（`list`/`show`/`approve`/`reject`/`reset`）
* `scripts/autodraft_visual_from_trees.py`：由已核准推理樹批次生成視覺動畫草稿 CLI 腳本（`--tree-id`／`--all`，狀態恆為 `pending`）
* `tests/test_migrate_visual_assets.py`、`tests/test_visual_ir.py`、`tests/test_visual_writer.py`、`tests/test_visual_generator.py`、`tests/test_visual_cli.py`、`tests/test_visual_match.py`、`tests/test_visual_serving.py`、`tests/test_visual_stats.py`、`tests/test_consult_visual_ui.py`：Phase 29 一般醫學視覺解說卡資料層、IR 驗證、預生成、審核、比對、事件計數與前端渲染測試
* `src/visual/blueprints.py`：視覺場景 Blueprint 參數規格單一來源、調色盤代號常數、預設值與合併驗證函式
* `src/web/static/visual_engine.js`：視覺場景引擎前端純函式主程式（`ClinicVisual`、進度 $u$ 驅動、零被禁 API）
* `scripts/export_visual_bundle.py`：視覺解說卡 Bundle 唯讀匯出 CLI 腳本（`--allow-pending` 嚴禁用於正式庫）
* `demo/visual/player.html`、`demo/visual/player.js`：通用解說播放器展示頁面與控制腳本（嚴格路徑檢驗、外連預約卡）
* `demo/visual/render_video.py`：泛化 MP4 影片匯出腳本（支援 `--bundle`、無頭 Chromium 截圖、ffmpeg H.264 無聲合成）
* `data/visual/skeletons/hyaluronic-acid-filler.json`：玻尿酸填充原理視覺解說卡固定場景骨架定義檔（第二主題零 JS 改動證明）
* `docs/visual-blueprints.md`：視覺解說卡 Blueprint 規格與新增實作指南
* `tests/test_visual_blueprints.py`、`tests/test_visual_engine_static.py`、`tests/test_visual_engine_browser.py`、`tests/test_visual_bundle.py`、`tests/test_visual_player.py`、`tests/test_visual_video.py`、`tests/test_consult_engine_browser.py`、`tests/test_visual_second_topic.py`：Phase 30 視覺場景引擎規格、靜態安全、瀏覽器契約、Bundle 匯出、通用播放器、MP4 匯出與第二主題測試
* `tests/test_visual_autodraft.py`、`tests/test_visual_admin_api.py`、`tests/test_visual_review_ui.py`：Phase 31 由推理樹自動生成動畫草稿、管理審核 API 與審核介面「🎬 待簽核動畫」分頁測試
* `src/visual/auto_promotion.py`：診所核准資產自動昇華一般醫學核心模組（去診所化、複合唯一鍵無損共存）
* `scripts/promote_clinic_assets_to_general.py`：診所核准資產手動與批次自動昇華 CLI 工具
* `scripts/run_hermes_batch_49.py`：49 筆已核准推理樹專科動畫全自動批次生成與總結報告腳本
* `scripts/capture_plan32_scenes.py`、`scripts/capture_plan33_scenes.py`、`scripts/capture_scene3_evolution.py`：專科解剖圖元與三階段修復歷程無頭瀏覽器抽幀截圖工具
* `plan32_gallery.html`、`plan33_gallery.html`：專科動作、病理對照與修復歷程整合展示藝廊（含 HTML5 MP4 播放器）
* `.agents/skills/clinic-visual-batch/SKILL.md`：本地大模型批次生成與 Hermes Agent 自動化監控規範
* `tests/test_auto_promotion.py`：Phase 32 診所核准即自動昇華一般醫學資料層與邏輯測試
* `src/pageindex/tree_navigator.py`：PageIndex 推理樹節點導航、VectifyAI Schema 無損匯出與長文件依章節 TOC 均衡濃縮模組（`tests/test_tree_navigator.py`）
* `src/visual/icd10_catalog.py`、`src/visual/icd10_enrichment.py`、`data/icd10/primary_care_36_catalog.json`：Phase 35 臺灣基層診所 6 大專科（36 項 ICD-10-CM 常見疾病）器官病理藍圖（`pathology_mechanism`）、非手術誘因對照、三階段病程與四段式臨床知識管線（`scripts/seed_icd10_primary_care.py`、`scripts/enrich_icd10_primary_care.py`、`tests/test_icd10_primary_care.py`）
* `src/visual/harness_optimizer.py`、`data/visual/harness_lessons.json`、`scripts/harness_check.sh`：Phase 36 ClinicBrain Native Harness²（雙層遞迴自進化馬具：跨任務治理經驗記憶庫、臨床語意對齊評分器、`--k` 多候選探索與 V2 審核晉升自動沉澱，`tests/test_harness_optimizer.py`）
* `src/pageindex/text_harness.py`：Phase 37 Text Native Harness²（將雙層遞迴擴展至 FAQ 答案生成與推理樹四段式提煉；支援 36 項基層 ICD-10 疾病升格一般醫學共用推理樹，`tests/test_icd10_trees_and_text_harness.py`）
* `src/scraper/playwright_scraper.py`：Phase 38 Playwright 無頭 Chromium 動態網頁擷取器（`tests/test_playwright_scraper.py`）
* `src/scraper/site_crawler.py`：Phase 38 同網域廣度探索爬蟲、Sitemap 種子與路徑優先級排序（`tests/test_site_crawler.py`）
* `src/scraper/distill_pipeline.py`：Phase 38 智能知識提煉管線，由網頁內文自動生成 pending FAQ 與 PageIndex 推理樹（`tests/test_scraper_distill_pipeline.py`）
* `scripts/dedup_visual_assets.py`：Phase 39 視覺資產全庫去重與歷史舊版淘汰腳本（支援 `--dry-run`）
* `src/visual/nhi_dedup.py`：Phase 39 健保 200 大疾病去重篩檢器（`data/nhi_primary_care_200.json` 目錄比對）
* `data/nhi_primary_care_1_400_index.json`：Phase 40 臺灣健保基層門診 1-400 大疾病標準索引目錄（全景 400 筆，西醫 235、中醫 76、牙醫 48 與專科手術）
* `data/nhi_primary_care_201_400.json`：Phase 40 第 201 至 400 項次級盛行疾病專科目錄（200 筆標準種子）
* `src/query/nhi_index.py`：Phase 40 健保 1-400 疾病全景索引檢索與 LLM 選取模組（FTS5 trigram 混合分流，`tests/test_nhi_index.py`）
* `OriginalData/`：NHI 原始資料（gitignored，261MB，唯讀參考）
* `.planning/`：GSD 工作流程狀態（`HANDOFF.json`、`phases/`、`VISION-EXPANSION.md` 願景規劃）

---


---

## 6. 未來里程碑規劃 (Future Roadmap & Next To Do)

* **Phase 39（已交付）：健保 200 大疾病動畫批次編譯、全景審核矩陣與資產去重**
  - 完成雙模型編譯流程（DeepSeek 提煉部位特徵 + 本地 8080 編譯 24 秒 IR）。
  - 新增牙科 (`dental_oral`)、中醫 (`tcm_meridian`) 等專科圖元藍圖。
  - 後台實裝「臨床知識庫資產審核全景矩陣」與「🎬 醫學動畫管理」快捷膠囊。
  - 實施全庫視覺資產去重，剔除 161 筆歷史舊版，收斂為 198 筆唯一權威 24 秒醫學動畫。
* **Phase 40（已交付）：臺灣健保 201-400 大次級盛行疾病動畫管線與全景索引擴充 (NHI 201-400 Scale & Index Expansion)**
  - 建立 1-400 大基層疾病資料庫全景索引（`nhi_catalog_1_400` + `nhi_catalog_fts`），提供 LLM 在診所諮詢時精準引用。
  - 擴充第 201 至 400 項次專科解剖圖元（眼科黃斑部、耳鼻喉哮吼聲帶、泌尿精索、牙周 GTR、中醫特種針法）。
  - DeepSeek 與本機雙模自癒生成 200 筆 24 秒動畫草稿，完成 Playwright 抽幀審計與 200 筆 pending 入庫（全庫收斂為 400 筆資產）。
* **Phase 41：動態規格標準化與 3D 臨床解剖探索 (Motion-Prompt Integration & BodyVista 3D Anatomy PoC)**
  - 將 `motion-prompt` 動態規格與緩動預設抽取為輕量模組整合至 `clinic-visual-batch`。
  - 本機 clone `FreedomIntelligence/BodyVista` 執行沙盒 PoC，評估 3D 解剖模型檔案體積與醫美專科精細度。
  - 若 PoC 通過，規劃 3D 解剖檢視器前端組件與 PageIndex `doc_id` 自動連動架構。
* **Phase 44：次世代生動向量視覺引擎全面升級 (Next-Gen Dynamic Vector Visual Engine)（優先執行中）**
  - 在 `visual_engine.js` 封裝 `ClinicMotion` 物理數學庫（非線性緩動、果凍回彈、呼吸微律動）。
  - 全量升級 11 大專科藍圖（2.5D 半透明體積漸層、高光掃過、深層環境陰影與同心圓漣漪）。
  - 對照場景顫動與修復時間軸金色粒子綻放演繹。
  - Playwright 確定性渲染驗證，零資料庫遷移，使全庫 398 部動畫立竿見影煥然一新。
* **Phase 43：自動化動態解說動畫影片佇列 (Automated Explainer Video Queue)（Phase 44 完成後接續）**
  - 整合 `demo/visual/render_video.py` 與夜間批次排程，將已升級次世代光影之 24 秒動畫自動渲染為 1080p H.264 MP4（16:9 橫屏與 9:16 豎屏雙規格）。
  - 供診所電視看板、衛教平板離線循環播放與社群媒體短影音推播。
* **Phase 42：病人端多診所聯合諮詢與即時引導 (Multi-Clinic Patient Federated Consultation)**
  - 在病人諮詢端點支援自適應推薦診所與院所特約醫師門診時段。
  - 動態關聯已昇華之基層 ICD-10 解說動畫卡，並強化門診就診預約引導。
* **Phase 51–52（已交付）：NHI400 解剖映射對齊與全庫 398 筆雙層深度稽核**
  - `scripts/build_nhi400_manifest.py`、`scripts/audit_manifest_anatomy.py` 與 `scripts/audit_db_visual_assets.py --strict` 建立「語意器官系統 + `visual_engine.js` `pmPickAnatomyDrawer()`」雙層稽核，確保 398 筆（320 筆 `pathology_mechanism`）零錯配。
  - `src/web/static/visual_engine.js` `PATHO_ORGAN_SYSTEMS` 補齊全部 15 個器官系統，並於 `src/visual/video_queue.py` `compute_ir_sha256()` 納入 `visual_engine.js` SHA-256 salt 連動增量快取。
* **Phase 53（已交付）：雙軌混合衛教系統與全庫 398 筆 `edu_json` 升級**
  - 新增 `care_redflag` 藍圖（`src/visual/blueprints.py`、`src/visual/ir.py`、`src/web/static/visual_engine.js` `drawCareRedflag()`，嚴格限縮於 `y <= 392` 避開字幕區）。
  - `visual_assets` 新增 `edu_json` / `edu_updated_at`（`src/visual/edu_schema.py`、`src/visual/edu_generator.py`、`scripts/generate_edu_batch.py`），鎖定 Phase 52 已核定 `organ_system` 與 `anatomy_target` 並完成全庫 398/398 筆生成與 398 支橫屏 MP4 重渲。
  - 新增 `GET /api/v1/visual/edu/{topic_key}`（`review_status = 'approved'` + `deep_mask_prices()`）與獨立可列印單張 `GET /edu/{topic_key}`（`src/api/app.py`、`src/web/static/edu.html`、`edu.js`）。

