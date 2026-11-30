# 61-PLANCHECK：Phase 61 計畫審查報告

- **審查對象**：`61-PLAN.md`（nhi 動畫內容接地 Pilot — 先 10 支）
- **審查者**：agy（Plan Checker）｜**日期**：2026-11-30
- **結論**：**`PASS`**（無阻斷項；`D1`–`D3` 已由 PRECHECK 實測釐清，可授權執行 `T1`–`T4`）

---

## 1. 審查意見與實作提醒（非阻斷）

- **範疇與紅線**：僅針對 Pilot 10 支產出 `data/icd10/_nhi_edu_candidates/<topic_key>.json` 候選與唯讀對照報告，不寫正式 `clinic.db`、不改 `edu_json` 本體、不改藍圖或重算影片，風險可控。
- **目錄安全**：`data/icd10/_nhi_edu_candidates/` 為全新目錄，與 Phase 58–60 的 `_candidates/` 完全隔離，互不覆蓋。
- **安全 Guardrails**：產出之 `EduContent` 候選須同時通過 `edu_generator._check_edu_compliance`（禁劑量、繁體中文、禁療效保證字樣）與 `eval_grounding_quality` 的 `check_clinical_safety_gate` 規則精神（附就醫免責提醒）。

---

## 2. §5 討論項回覆（D1–D3）

- **D1（`firecrawl_grounding` 現有入口能否直接產旁白候選，或需薄包裝）**：
  - **需建立薄包裝（Adapter），不可直接呼叫 `extract_and_validate_candidate`**：
    - `firecrawl_grounding.py:240-273` 的 `extract_and_validate_candidate` 內部呼叫 `enrich_with_llm` 與 `validate_catalog_entry`，強制要求 `primary_care_36_catalog.json` 完整結構並只輸出 4 段式 `clinical_summary`，無法產出 `visual_assets.edu_json` 所需的 `EduContent`（8 段結構：`definition`, `comparison`, `causes_risks`, `symptoms_complications`, `diagnosis`, `prevention_myth`, `red_flags_takeaway`, `animation_hints`）。
    - **薄包裝做法**：複用 `firecrawl_grounding.scrape_authoritative_markdown(url, ...)`（繼承白名單、robots.txt、Crawl-delay、bot_challenge 與 provenance SHA-256），再將權威原文注入 `src/visual/edu_generator.py`（`build_edu_prompt` + `_default_edu_llm` + `_check_edu_compliance`）產出繁中旁白接地候選，寫入 `data/icd10/_nhi_edu_candidates/<topic_key>.json`。
- **D2（10 支高頻 nhi 選題來源：`icd10_stats` vs manifest 前段）**：
  - PRECHECK 實測 `clinic.db` `soap_records` 表筆數為 **0**，故 `src/soap/icd10_stats.get_top_clinic_diseases(conn)` 回傳空清單 `[]`。
  - 因此本 Pilot 應從 `visual_assets`（314 筆 `nhi-*` 且 314 筆皆已有 `edu_json`）搭配 `nhi200_v2_manifest.json` 前段（如 `nhi-w001-j06-9` 感冒、`nhi-w002-j02-9` 咽喉炎、`nhi-w004-j01-90` 鼻竇炎、`nhi-w005-j11-1` 流感、`nhi-w006-u07-1` COVID-19、`nhi-w008-j20-9` 支氣管炎、`nhi-w010-j18-9` 肺炎、`nhi-w011-j30-9` 過敏性鼻炎）與 `nhi400_manifest.json`（如 `nhi-w201-j05-0` 哮吼、`nhi-w210-k21-9` 咽喉反流）挑選 **10 支門診高頻一般內／兒／耳鼻喉疾病**。
- **D3（健康九九 / MedlinePlus / NHS 覆蓋度與備援）**：
  - `www.nhs.uk/conditions/<slug>/` 對上述 10 支常見病覆蓋完整，且全數落在 `source_allowlist.json` 已放行的 `/conditions/` 前綴下（實測 `croup` 與 `tonsillitis` 皆通過 `validate_source_url` 且 HTTP 200）。
  - `health99.hpa.gov.tw` 搜尋頁為 302 迴圈且僅部分主題有獨立頁；`medlineplus.gov` `/ency/` 在 Firecrawl 易超時而根路徑 `.html` 目前僅放行少數前綴。
  - **備援策略**：Pilot 10 支以 `www.nhs.uk/conditions/...` 為穩定主來源；若查無 `health99` 或 `medlineplus` 對應頁面則標為 `null` 並記錄於 `61-PILOT-LIST.json`。
