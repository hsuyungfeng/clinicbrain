# 61-PRECHECK：Phase 61 唯讀前置檢查報告

- **工作目錄**：`/home/hsuyungfeng/DevSoft/clinicbrain`
- **實測者**：agy｜**日期**：2026-11-30
- **紅線遵守**：全程唯讀查碼、SQLite (`?mode=ro`) 檢視、2 筆 URL HEAD 抽查；未修改程式、未爬網大量頁面、未寫 DB、未碰 `golden/`。

---

## 1. D1：`firecrawl_grounding.py` 與 `edu_json` 結構差異

- **`firecrawl_grounding.extract_and_validate_candidate`（L216–289）**：
  - 呼叫 `enrich_with_llm` + `validate_catalog_entry`，要求完整 36 主題 catalog entry 結構，輸出欄位為 4 段式 `clinical_summary`。
- **`clinic.db` `visual_assets.edu_json`（`src/visual/edu_schema.py` `EduContent`）**：
  - 實測 `visual_assets` 共 399 筆，其中 **`nhi-*` 共 314 筆（314/314 皆已有 `edu_json`）**。
  - `edu_json` 實際 keys：`['topic_key', 'title', 'definition', 'comparison', 'causes_risks', 'symptoms_complications', 'diagnosis', 'prevention_myth', 'red_flags_takeaway', 'animation_hints']`。
- **結論**：無法直接呼叫 `extract_and_validate_candidate`，需建立薄包裝：複用 `scrape_authoritative_markdown()` 取得 `markdown` + `provenance`，再呼叫 `src/visual/edu_generator.py` 生成接地 `EduContent` 候選寫入 `data/icd10/_nhi_edu_candidates/<topic_key>.json`。

---

## 2. D2：`icd10_stats` 與 `nhi` 清單實測

- `clinic.db` `soap_records` 表筆數：**0** → `src/soap/icd10_stats.get_top_clinic_diseases(conn)` 回傳空清單 `[]`。
- `data/visual/nhi400_manifest.json`：200 筆（200 筆皆在 `visual_assets`）。
- `data/visual/nhi200_v2_manifest.json`：200 筆（111 筆在 `visual_assets`，含 `nhi-w001-j06-9` 感冒、`nhi-w002-j02-9` 咽喉炎、`nhi-w004-j01-90` 鼻竇炎、`nhi-w005-j11-1` 流感、`nhi-w006-u07-1` COVID-19、`nhi-w008-j20-9` 支氣管炎、`nhi-w010-j18-9` 肺炎、`nhi-w011-j30-9` 過敏性鼻炎等常見病）。

---

## 3. D3：權威來源白名單與抽查結果

- 抽查 2 筆 NHS.uk URL 驗證 `validate_source_url`（含 `source_allowlist.json` 與 `robots.txt`）及 HTTP HEAD：
  - `https://www.nhs.uk/conditions/croup/` → **PASS**，HTTP 200（`UK Open Government Licence v3.0 (OGL)`）
  - `https://www.nhs.uk/conditions/tonsillitis/` → **PASS**，HTTP 200（`UK Open Government Licence v3.0 (OGL)`）
- 確認 `data/icd10/_nhi_edu_candidates/` 為獨立新目錄，不會覆蓋既有 `_candidates/` 或改寫 `clinic.db`。
