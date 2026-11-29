# 58-SUMMARY：Firecrawl × ICD-10 權威接地（MVP）實作總結

> **執行日期**：2026-11-29 17:34 CST  
> **執行人員**：agy (Executor)  
> **依據計畫**：`/home/hsuyungfeng/DevSoft/clinicbrain/.planning/phases/58-firecrawl-icd10-grounding/58-PLAN-v2.md`（58-PLANCHECK-v2 PASS）  
> **紅線遵循**：未改 `primary_care_36_catalog.json`、`golden/`、`blind/`、manifest 與 `doctor-toolbox-post/firecrawl/*`；未自動入庫／算繪動畫／排程；未寫 `clinic.db`／`rag.db`；未 push、未重啟服務。

---

## 執行成果總覽

1. **T1 複用既有 Firecrawl (`127.0.0.1:3002`)**：
   - 未自架新容器，直接連接 `127.0.0.1:3002`（健康檢查回傳 `HTTP 200 {"message":"Firecrawl API"}`）。
   - 已於 `/home/hsuyungfeng/DevSoft/notes/local-ports.md` 補登記 `:3002`。
2. **T2 來源白名單與法遵（`data/icd10/source_allowlist.json`）**：
   - 納入 `medlineplus.gov`（`/ency/`, `/healthtopics/`, NIH Public Domain）、`www.nhs.uk`（小寫 `/conditions/`, UK OGL v3.0 標注）、`health99.hpa.gov.tw`（`Crawl-delay: 1.0`），明確排除遭 WAF 封鎖的台灣e院（`sp1.hso.mohw.gov.tw`）。
   - 透過 `src/scraper/policy.py::check_url_allowed()` 與 `robots.txt` 前置檢查阻擋非白名單與 WAF 頁面。
3. **T3–T4 兩段式權威接地管線（`src/visual/firecrawl_grounding.py`）**：
   - 階段一：Firecrawl `/v1/scrape` 取乾淨 Markdown，附帶完整 `provenance`（`source_url`、`fetched_at_utc`、`markdown_sha256`、`license`、`attribution`）。
   - 階段二：經 `clinicbrain` `GENERATION_LOCK` + 跨行程 `8080` 鎖呼叫本地 `llama-server`，透過 `icd10_enrichment.enrich_with_llm()` 萃取並過 `validate_summary()` 與 `validate_catalog_entry()`。
   - **3 碼實跑驗收**（全數產出至 `data/icd10/_candidates/`，`status: "candidate"`, `applied: false`）：
     - `J06.9`（`https://www.nhs.uk/conditions/common-cold/`）→ `llm`（`icd-j069-uri.json`，sha256 前綴 `26dff82331a2`）
     - `J45.909`（`https://www.nhs.uk/conditions/asthma/`）→ `offline_fallback`（`icd-j45909-asthma.json`，sha256 前綴 `3fec406c5938`，LLM 未過護欄自動退回離線種子庫）
     - `H66.90`（`https://www.nhs.uk/conditions/ear-infections/`）→ `llm`（`icd-h6690-otitis-media.json`，sha256 前綴 `8e89361e1b05`）
4. **T5–T6 品質量測與覆蓋率建議（`scripts/eval_grounding_quality.py`）**：
   - 產出 `/home/hsuyungfeng/DevSoft/clinicbrain/reports/grounding/20261129.{json,md}`：
     - **接地率（Grounding Rate）**：`100.00%`（3/3）
     - **規則一致性（Rule Consistency）**：`100.00%`（3/3）
     - **臨床安全 Gate 通過率**：`100.00%`（3/3）
   - T6 唯讀查詢 `clinic.db`（`icd10_stats.get_top_clinic_diseases`），確認目前高頻碼已覆蓋。
5. **T7 單元測試（`tests/test_firecrawl_grounding.py`）**：
   - 全數 mock（不打網路／Firecrawl／LLM／DB），覆蓋白名單阻擋、兩段式 provenance、WAF/bot-challenge 攔截、安全 gate 阻擋植入治療建議/劑量樣本（FAIL）與放行正常樣本（PASS）、報告彙總。
   - 執行結果：**5 passed in 1.51s**。

---

## Hash 不變性與 `git diff` 核對

| 檔案路徑 | 執行前 SHA-256 | 執行後 SHA-256 | 狀態 |
| :--- | :--- | :--- | :--- |
| `data/icd10/primary_care_36_catalog.json` | `2c0c5d8f525fb1da344c5e348e028b20ae501752afea78e3b5d226beed5eb726` | `2c0c5d8f525fb1da344c5e348e028b20ae501752afea78e3b5d226beed5eb726` | **不變** |
| `data/visual/golden/tree_blueprints_49.json` | `c793cc354fcb9ed6e8e94914fbfcfe6b553928c37b6a2706c6ac83df4d128402` | `c793cc354fcb9ed6e8e94914fbfcfe6b553928c37b6a2706c6ac83df4d128402` | **不變** |

* **新增／允許檔案**：`data/icd10/source_allowlist.json`、`src/visual/firecrawl_grounding.py`、`scripts/eval_grounding_quality.py`、`tests/test_firecrawl_grounding.py`、`data/icd10/_candidates/*.json`、`reports/grounding/20261129.{json,md}`、`/home/hsuyungfeng/DevSoft/notes/local-ports.md`（補記 `:3002`）。

---

## 測試指令與輸出

```bash
cd /home/hsuyungfeng/DevSoft/clinicbrain && .venv/bin/pytest tests/test_firecrawl_grounding.py -v
```
```text
tests/test_firecrawl_grounding.py::test_source_allowlist_blocks_unlisted_and_waf_domains PASSED [ 20%]
tests/test_firecrawl_grounding.py::test_two_stage_scrape_and_extract_writes_candidate_with_provenance PASSED [ 40%]
tests/test_firecrawl_grounding.py::test_bot_challenge_blocked_during_scrape PASSED [ 60%]
tests/test_firecrawl_grounding.py::test_clinical_safety_gate_blocks_treatment_advice_and_passes_normal PASSED [ 80%]
tests/test_firecrawl_grounding.py::test_eval_grounding_quality_report_aggregation PASSED [100%]
============================== 5 passed in 1.51s ===============================
```
