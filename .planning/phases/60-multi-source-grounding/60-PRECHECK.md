# 60-PRECHECK：多來源 URL 實測與管線相容性檢查報告

> **實測日期**：2026-11-29 18:37 CST  
> **實測人員**：agy (Plan Checker)  
> **工作目錄**：`/home/hsuyungfeng/DevSoft/clinicbrain`  
> **操作原則**：嚴格唯讀實測，不改程式、不大量爬網。

---

## 1. T1 實測：MedlinePlus 與健康九九對應 URL 與穩定性

### MedlinePlus（`/ency/article/*.htm`）
* **實測指令與結果**：
  ```text
  https://medlineplus.gov/ency/article/000678.htm -> HTTP/2 200 (AmazonS3) <title>Common cold: MedlinePlus Medical Encyclopedia</title>
  https://medlineplus.gov/ency/article/000141.htm -> HTTP/2 200 (AmazonS3) <title>Asthma: MedlinePlus Medical Encyclopedia</title>
  https://medlineplus.gov/ency/article/000638.htm -> HTTP/2 200 (AmazonS3) <title>Ear infections in children - acute: MedlinePlus Medical Encyclopedia</title>
  ```
* **結論**：3 個試點 ICD 皆有穩定靜態 `/ency/` 頁面（無動態 query、無需登入、無需 JS 渲染、符合 `source_allowlist.json` `["/ency/", "/healthtopics/"]` 與 `robots.txt`）。

### 健康九九（`health99.hpa.gov.tw`）
* **實測結果**：
  - `sitemap.xml` 共有 116 筆 `Subject/Detail` / `HealthEducation/Detail` URL。
  - 單頁詳細文章（實測 `https://health99.hpa.gov.tw/health99/Subject/Detail/11325?nodeId=10`）回傳 **HTTP 200 靜態 SSR HTML（130,967 bytes）**，無需登入、無需 JS 即可取文。
  - 但 `/health99/Search?keyword=...` 站內搜尋頁未帶 cookie 時會出現 302 無限重導向，需於實作階段透過 Playwright／瀏覽器（或 Firecrawl `/scrape`）一次查出氣喘等文章的穩定 `Detail` URL；`robots.txt` 允許抓取，須遵守 `Crawl-delay: 1`。

---

## 2. 現有管線重用性與相容性檢查

### (1) `extract_and_validate_candidate(entry, source_url)` 重用性
* 檢查 `src/visual/firecrawl_grounding.py`（L187–260）：
  - 目前固定輸出檔名為 `out_dir / f"{enriched_entry['topic_key']}.json"`，若直接對同一個 `entry` 跑多個來源會彼此覆蓋。
  - **需擴充**：新增可選參數 `source_name: Optional[str] = None`（設定為 `nhs` / `medlineplus` / `health99` 時輸出為 `<topic_key>__<source_name>.json`，並寫入 `provenance["source_name"]`），未傳時維持原檔名以確保 Phase 58/59 既有測試向後相容。

### (2) 候選檔改名 `<topic_key>__<source>.json` 對既有讀取的影響
* 檢查 `scripts/eval_grounding_quality.py`（L188）：
  - 目前使用 `sorted(c_dir.glob("*.json"))` 讀取所有候選檔，改名後**不會破壞檔案讀取**。
  - 但 T4 須擴充彙總邏輯，依 `topic_key`（或 `icd10_code`）分組呈現各來源的狀態、真·原文接地率與跨來源規則式一致性比對（而非單純當成獨立總數統計）。

### (3) `health99` 繁中原文與 Grounded Prompt
* 檢查 `src/visual/firecrawl_grounding.py`（L169–178）：
  - 目前 `_build_grounded_prompt()` 固定寫「`請僅依據下方內容翻譯並彙整為繁體中文`」。
  - 對於 `health99`（`allowlist` 中 `language == "zh-TW"`），**需要跳過翻譯語氣**，改為「`請直接依據下方繁體中文權威原文精煉為衛教摘要，勿改寫臨床事實`」。
