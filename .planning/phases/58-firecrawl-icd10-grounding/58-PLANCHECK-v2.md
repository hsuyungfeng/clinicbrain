# 58-PLANCHECK-v2：Firecrawl × ICD-10 權威接地（修訂版 v2）複核報告

> **複核日期**：2026-11-29 17:26 CST  
> **複核人員**：agy (Plan Checker)  
> **複核對象**：`/home/hsuyungfeng/DevSoft/clinicbrain/.planning/phases/58-firecrawl-icd10-grounding/58-PLAN-v2.md`  
> **操作原則**：只審查，不改程式、不 commit。

---

## 審查結論：【PASS】

修訂版 `58-PLAN-v2.md` 已完整吸收 `58-PLANCHECK.md` 與 `58-PRECHECK.md` 之實測回饋，**原阻斷項 B1、B2 皆已徹底解除，無新增阻斷項，准予進入執行階段**。

---

## 阻斷項複核結果

| 原阻斷項 | 複核結果 | 驗證依據（`58-PLAN-v2.md`） |
| :--- | :--- | :--- |
| **B1**：`:3002` 撞埠與 `/extract` 無 LLM／缺鎖／缺護欄 | **已解除** | T1 改為複用既有 `:3002` Firecrawl（不自架第二套 compose）；T3 改為兩段式：`/scrape` 取 Markdown → `clinicbrain` 本地 `enrich_with_llm`（走 `llm_lock` + `:8080` 與 `validate_summary()` 醫療護欄）；驗收條件 1 不再要求 `/extract`。 |
| **B2**：台灣e院 WAF 封鎖 | **已解除** | §1 白名單已明確排除 `sp1.hso.mohw.gov.tw`，僅保留實測允許的 `medlineplus.gov`、`www.nhs.uk`（OGL 標注 + 小寫 `/conditions/`）、`health99.hpa.gov.tw`（遵守 `Crawl-delay: 1`）。 |

---

## 特別確認項目

1. **兩段式萃取與 `:8080` 護欄確認**：
   - `/scrape` 只負責抓頁轉 Markdown；第二段萃取明確走 `clinicbrain` 本地 `enrich_with_llm`（繁體中文、零阿拉伯數字、禁劑量／價格／保證療效），並受本地 LLM 鎖保護。
2. **候選與真值隔離確認**：
   - T3/T4 產物僅寫入 `data/icd10/_candidates/<icd>.json`（`status: "candidate"`, `applied: false`）與 `reports/grounding/`，嚴禁寫入或修改 `golden/`、`blind/`、`primary_care_36_catalog.json` 與 manifest。
3. **跨專案收緊 `:3002` 綁定確認**：
   - T1 與 §3 紅線皆已明確標註：`doctor-toolbox-post/firecrawl` compose 改綁 `127.0.0.1:3002` 屬跨專案變更，**須先經使用者同意方得修改**；未獲同意前僅於 `clinicbrain` 端以 localhost 呼叫。

---

## 討論項（D1）
* **D1（實作提醒：跨行程 LLM 鎖）**：`clinicbrain/src/pageindex/llm_lock.py` 提供 `GENERATION_LOCK`（行程內執行緒鎖）；實作 T3 呼叫 `:8080` 時，建議同時包入跨專案共用的 `/tmp/local_llm_8080.lock`（`infra/prefect/llm_lock.py::acquire_llm_8080_lock`，採可選匯入降級），以防與 `TWstock`／`doctor-toolbox-post` 夜間任務搶佔 `:8080` slot。
