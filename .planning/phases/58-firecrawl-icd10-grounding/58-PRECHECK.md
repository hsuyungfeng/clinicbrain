# 58-PRECHECK：Firecrawl 自架、來源合規與 Schema 對齊實測報告

> **實測日期**：2026-11-29 17:24 CST  
> **實測人員**：agy (Plan Checker)  
> **工作目錄**：`/home/hsuyungfeng/DevSoft/clinicbrain`  
> **操作原則**：嚴格唯讀實測，不改程式、不大量爬網、不觸碰 `golden/`／`blind/`。

---

## §6 四項未知查證結果

### A. 本機 Docker 與 Firecrawl 自架現況
* **實測指令與輸出**：
  ```text
  Docker version 29.7.1, build e9452d6
  Docker Compose version v5.3.1
  Mem: 60Gi (available 38Gi) | Disk (/): 282G available
  ```
* **關鍵發現（本機已有執行中的 Firecrawl）**：
  - `docker ps` 顯示來自 `/home/hsuyungfeng/DevSoft/doctor-toolbox-post/firecrawl` 的 6 個容器已正在運行：
    `firecrawl-api-1`、`firecrawl-rabbitmq-1`、`firecrawl-nuq-postgres-1`、`firecrawl-foundationdb-1`、`firecrawl-playwright-service-1`、`firecrawl-redis-1`。
  - `curl -s -m 5 http://127.0.0.1:3002/` 回傳：
    `{"message":"Firecrawl API","documentation_url":"https://docs.firecrawl.dev"}`。
  - `docker inspect firecrawl-api-1` 顯示：
    - 埠綁定為 `0.0.0.0:3002->3002/tcp`（**未限定 `127.0.0.1`**，建議調整 compose 僅綁 `127.0.0.1`）。
    - LLM 環境變數：`OPENAI_BASE_URL=`、`MODEL_NAME=`、`OLLAMA_BASE_URL=` **全數為空**（`OPENAI_API_KEY=not-needed`）。
* **結論**：Docker 環境與記憶體資源充裕；可直接複用既有 `:3002` Firecrawl 的 `/scrape` 端點，但因 `/extract` 無配置模型且會繞過 `clinicbrain` 的 `llm_lock`，**應改採 `/scrape` + 本地 `enrich_with_llm` 兩段式**。

### B. 目標來源 `robots.txt`、授權與可用性實測
| 來源 | 網域 | 授權 | `robots.txt` 實測結果 | 可用性結論 |
| :--- | :--- | :--- | :--- | :--- |
| **MedlinePlus** | `medlineplus.gov` | NIH 公眾領域 | 僅禁 `/xml/`、`/cgi/`、`/feeds/` 等；衛教條目（`/ency/`、`/healthtopics/`）**允許** | **可用**（英文權威來源） |
| **NHS.uk** | `www.nhs.uk` | 英國政府 OGL（須標注） | `Disallow: /Conditions/`（大寫 C）；小寫 `/conditions/<topic>/`（除少數 covid 頁）**允許** | **可用**（須留意小寫路徑與 OGL 標注） |
| **國健署健康九九** | `health99.hpa.gov.tw` | 台灣政府公開衛教 | `Crawl-delay: 1`，僅禁 `/bin/`、`/Views/`、`/*.config` 等後台；一般文章**允許** | **可用**（繁體中文首選） |
| **台灣e院** | `sp1.hso.mohw.gov.tw` | 台灣衛福部 | `curl` 回傳 WAF 封鎖頁：`The requested URL was rejected` | **不可用（WAF 封鎖）**，建議本期排除 |

### C. 埠衝突對照（`notes/local-ports.md`）
* `notes/local-ports.md` 已登記：`3000`、`4200`、`5001`、`8000`、`8001/8002`、`8052`、`8080`、`15432`。
* `ss -tln` 實測確認 `:3002` 目前由既有的 `firecrawl-api-1` 佔用（Redis 6379、Postgres 5432 僅在 Docker 內部網路監聽，未曝露至 host）。
* 若複用現有 `:3002`（並將其收緊為 `127.0.0.1:3002` 且補登記於 `notes/local-ports.md`），**零埠衝突**。

### D. `src/visual/icd10_enrichment.py` Schema 對齊
* 讀取 `src/visual/icd10_enrichment.py`（L30–35, L551–661）：
  - `enrich_with_llm(entry, llm_call)` 接收的 JSON 輸出對應 `SUMMARY_KEYS` 四段式摘要：
    `pathophysiology`、`clinical_presentation`、`management_care`、`red_flags_prevention`（每段 12–160 字、**零阿拉伯數字**、禁保證用語、禁劑量與價格）。
  - 目前 `scenes[0..2]` 的結構與 `params`（`organ_label`, `lesion_label`, `trigger_label`, `defense_label`, `severity_level` 等）係由 `OFFLINE_KNOWLEDGE` 與 `SCENE23_ROWS` 靜態建構（L572–593, L656–659）。
  - `src/scraper/policy.py` 已具備完整的 `load_allowlist()` 與 `check_url_allowed()`（SSRF / robots / allowlist 檢查），T2 可直接沿用其 JSON 格式（`{"allowed_domains": [{"host": ..., ...}]}`）。

---

## 合規確認
* `clinicbrain/AGENTS.md` L221：`golden/` 與 `blind/` 不可變、維持唯讀；本計畫無任何寫入或反向對齊路徑。
* `clinic.db` / `rag.db` 唯讀連線機制不受本計畫影響。
