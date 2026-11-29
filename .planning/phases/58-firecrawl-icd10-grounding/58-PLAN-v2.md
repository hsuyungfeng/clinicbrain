# 58-PLAN-v2：Firecrawl × ICD-10 權威接地（修訂，解除 B1／B2）

> 作者：Claude（Planner）｜日期：2026-11-29｜取代 58-PLAN.md（v1）｜狀態：待 agy PLANCHECK-v2
> 專案：`./clinicbrain`｜代理工作目錄：`cd /home/hsuyungfeng/DevSoft/clinicbrain`（絕對路徑）
> 依據：58-PLANCHECK.md（FAIL，B1/B2）＋58-PRECHECK.md（agy，2026-11-29）

## 0. 改版原因（吸收 agy 回饋）
- **B1**：本機已有一套 Firecrawl 在 `:3002` 運行（來自 `doctor-toolbox-post/firecrawl`，6 容器），且其 `/extract` 未配置模型、會繞過 clinicbrain 的 `llm_lock` 與醫療護欄。
  → **複用既有 `:3002`**，採 **D1 兩段式**：Firecrawl 只用 `/scrape` 取乾淨 Markdown，**萃取改用 clinicbrain 本地 `enrich_with_llm`（走 `llm_lock` + `:8080`，套既有醫療 prompt 規範）**。取消「自架新 Firecrawl」與「要求 `/extract`」。
- **B2**：台灣e院（`sp1.hso.mohw.gov.tw`）有 WAF 封鎖程式擷取 → **本期排除**。

## 1. 來源白名單（經 agy robots 實測，本期確定）
| 來源 | 網域 | 授權 | 允許路徑 | 本期 |
| :--- | :--- | :--- | :--- | :--- |
| MedlinePlus | `medlineplus.gov` | NIH 公眾領域 | `/ency/`、`/healthtopics/` | ✅ 採用 |
| NHS.uk | `www.nhs.uk` | 英國政府 OGL（須標注） | 小寫 `/conditions/<topic>/` | ✅ 採用（provenance 記 OGL 標注） |
| 國健署健康九九 | `health99.hpa.gov.tw` | 台灣政府公開衛教 | 一般文章（`Crawl-delay: 1`，須遵守） | ✅ 採用（繁中首選） |
| 台灣e院 | `sp1.hso.mohw.gov.tw` | 衛福部 | — | ❌ WAF 封鎖，排除 |

## 2. 任務（修訂）
- **T1（改）複用既有 Firecrawl `:3002`**
  - 不自架新服務。健康檢查腳本確認 `http://127.0.0.1:3002/` 與 `/scrape` 可用。
  - **收緊綁定**：現為 `0.0.0.0:3002`；建議把該 compose 改綁 `127.0.0.1:3002`（此 compose 屬 `doctor-toolbox-post/firecrawl`，**跨專案共用介面變更，依 §1 先經使用者同意才改**；未同意則本期僅在 clinicbrain 端以 localhost 呼叫、並在風險欄註記曝露）。
  - 於 `notes/local-ports.md` 補登記 `:3002`（Firecrawl，doctor-toolbox-post 擁有）。
- **T2 來源白名單** `data/icd10/source_allowlist.json`：只含上表三個 ✅ 來源＋授權註記；沿用 `src/scraper/policy.py` 的 `{"allowed_domains":[{"host":...}]}` 格式與 `check_url_allowed()`（robots／SSRF／白名單前置）。對 health99 遵守 `Crawl-delay: 1`。
- **T3（改）兩段式擷取→本地萃取** `src/visual/firecrawl_grounding.py`
  - 階段一：呼叫 `:3002` `/scrape` → 乾淨 Markdown（只對白名單網域、先過 policy）。
  - 階段二：把 Markdown 餵 clinicbrain 既有 `src/visual/icd10_enrichment.enrich_with_llm`（**走 `llm_lock` + `:8080`**，套既有醫療 prompt：繁中、禁劑量、零阿拉伯數字等），產出對齊 IR 的四段 JSON。
  - 每筆附 `provenance`：`source_url + 擷取日期(UTC) + Markdown SHA-256 + license`。
  - 候選寫 `data/icd10/_candidates/<icd>.json`（`status:"candidate"`、`applied:false`），**不改** `primary_care_36_catalog.json`。
  - 單筆失敗（robots 拒絕／WAF／抽取空／`validate_summary()` 不過）記錄並續跑。
- **T4 接既有驗證**：候選一律過 `validate_summary()` / `validate_catalog_entry()`；通過者列入人工審核清單，**不自動入庫、不自動觸發動畫**。
- **T5 品質量測** `scripts/eval_grounding_quality.py`：(a) 接地率；(b) 事實一致性（見 D2：**本期先規則式＋人工抽查**，LLM-judge 列選配）；(c) 臨床安全 gate（偵測治療建議／劑量／處方字樣、確認 disclaimer）。報告 `reports/grounding/<YYYYMMDD>.{json,md}`，唯讀 production DB。
- **T6 覆蓋率擴充（唯讀）**：用 `src/soap/icd10_stats.get_top_clinic_diseases` 列未覆蓋高頻 ICD-10-CM 碼清單（只出清單）。
- **T7 測試**：白名單阻擋非清單網域、provenance 欄位完整、安全 gate 攔截治療建議樣本、規則式一致性解析；全 mock（不實打 Firecrawl／網路／LLM），fixture Markdown。

## 3. 紅線（同 v1，不變）
- 不寫／反向對齊／改 `golden/`、`blind/`（AGENTS.md L221）。
- 不自動改 `primary_care_36_catalog.json`、manifest；候選經人工醫師審核才入庫。
- 不自動算繪 RAEA 動畫、不接排程。
- 不爬付費／版權不清／WAF 封鎖來源；不提交金鑰。
- 不寫 `clinic.db`／`rag.db`；全程唯讀 production DB。
- 不 push、不重啟 clinicbrain 服務。**跨專案改 `doctor-toolbox-post/firecrawl` compose 須先經使用者同意（§1）。**

## 4. 驗收條件（修訂）
1. 健康檢查腳本確認既有 `:3002` 的 `/scrape` 可回應（**不**要求 `/extract`）。
2. 對至少 3 個現有 ICD 碼（J06.9、J45.909、H66.90）實跑「`/scrape` → 本地 `enrich_with_llm`」，產出帶完整 provenance 的候選檔，來源皆屬白名單三來源。
3. 安全 gate 攔截一筆植入「治療建議」測試樣本（FAIL），正常衛教樣本 PASS。
4. `eval_grounding_quality.py` 產出接地率／一致性／安全三項報告（JSON＋MD），可複核。
5. `git diff --stat` 僅涉及：`src/visual/firecrawl_grounding.py`、`scripts/eval_grounding_quality.py`、`data/icd10/source_allowlist.json`、新測試檔、`notes/local-ports.md`（補登記）；**未改** `primary_care_36_catalog.json`、`golden/`、manifest、`doctor-toolbox-post/firecrawl/*`（除非已獲同意收緊綁定）。
6. 執行前後 `golden/` SHA-256 與 `primary_care_36_catalog.json` hash 不變。

## 5. D2／D3 收斂（依 agy）
- **D2**：事實一致性本期**先規則式（關鍵詞／數值比對）＋人工抽查**，LLM-as-judge（Ornith）列為選配，避免以不穩定判官產生假信心。
- **D3**：ICD-10-CM↔WHO ICD-10／ICD-11 對應碼**列後續 phase**，本期只做 ICD-10-CM。

## 6. 待 agy 複核
Claude 已把 B1（複用 `:3002`＋兩段式）、B2（排除台灣e院）回寫計畫。請 agy 複核後將結論改為 PASS（Claude 不自行標記 PASS）。若仍有阻斷請續列。
