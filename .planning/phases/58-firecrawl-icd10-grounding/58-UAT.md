# 58-UAT：Firecrawl × ICD-10 權威接地 獨立驗收報告

> 驗收人：Hermes（Tester / Phase 07 獨立驗收角色）
> 日期：2026-11-29（CST，UTC+08）
> 專案：`/home/hsuyungfeng/DevSoft/clinicbrain`（全用絕對路徑，非 TWstock）
> 依據輸入：`58-PLAN-v2.md`、`58-SUMMARY.md`（＋ `58-PLANCHECK-v2.md` PASS、`58-PRECHECK.md`）
> 交付工作樹：commit `7731380`（wip: phase 57 paused）；本 phase 新檔案皆 **untracked**（未 commit、未 push、未重啟 clinicbrain 服務）

## 驗收範圍與紅線遵循
- 只驗收、不改程式；未執行任何寫入 production DB 的指令，未改 `golden/`、`blind/`，未改 `primary_care_36_catalog.json`。
- pytest 測試全數 mock（不打 Firecrawl／外部網路／本地 8080 LLM／production DB），並用 `tmp_path` 隔離輸出 → 本輪對 `clinic.db` 零寫入。
- 真值保護：`data/visual/golden/tree_blueprints_49.json` 與 `data/icd10/primary_care_36_catalog.json` 的 SHA-256 複核與 SUMMARY 一致，未動。

---

## 逐項驗證（PASS / FAIL ＋證據）

### (1) pytest tests/test_firecrawl_grounding.py 須 5 passed —— ✅ PASS
命令：`.venv/bin/python -m pytest tests/test_firecrawl_grounding.py -v -p no:cacheprovider`
結果：`5 passed in 1.42s`（重跑一次 `5 passed in 1.48s`；pytest 9.2.0 / Python 3.12.13）。
五項全過：
1. `test_source_allowlist_blocks_unlisted_and_waf_domains`
2. `test_two_stage_scrape_and_extract_writes_candidate_with_provenance`
3. `test_bot_challenge_blocked_during_scrape`
4. `test_clinical_safety_gate_blocks_treatment_advice_and_passes_normal`
5. `test_eval_grounding_quality_report_aggregation`

### (2) 三檔 candidate 皆 status:candidate、applied:false、provenance 四欄齊全 —— ✅ PASS
| 檔案 | ICD | status | applied | extraction_source | source_url | fetched_at_utc | markdown_sha256 | license |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| icd-j069-uri.json | J06.9 | candidate | false | llm | nhs.uk/conditions/common-cold/ | `2026-...T09:31:49…+00:00` | `26dff823…c36c30` (64) | UK OGL v3.0 |
| icd-j45909-asthma.json | J45.909 | candidate | false | offline_fallback | nhs.uk/conditions/asthma/ | `2026-...T09:32:24…+00:00` | `3fec406c…338a77` (64) | UK OGL v3.0 |
| icd-h6690-otitis-media.json | H66.90 | candidate | false | llm | nhs.uk/conditions/ear-infections/ | `2026-...T09:32:51…+00:00` | `8e89361e…36bb885` (64) | UK OGL v3.0 |

四欄（source_url / fetched_at_utc / markdown_sha256 / license）皆完整（並附 attribution、language 為加分欄）。全部來源皆屬白名單三來源之一（本期三碼實跑皆取 NHS.uk）。

### (3) ground-truth SHA-256 與 58-SUMMARY 記載一致（真值未變）—— ✅ PASS
```
data/icd10/primary_care_36_catalog.json  2c0c5d8f525fb1da344c5e348e028b20ae501752afea78e3b5d226beed5eb726
data/visual/golden/tree_blueprints_49.json  c793cc354fcb9ed6e8e94914fbfcfe6b553928c37b6a2706c6ac83df4d128402
```
兩者皆與 58-SUMMARY「執行前＝執行後」欄記載完全相同；`git diff --stat -- data/icd10/primary_care_36_catalog.json` 為空（未改）。

### (4) 讀碼確認兩段式：policy.check_url_allowed＋robots／萃取走本地 enrich_with_llm／不改 catalog —— ✅ PASS
`src/visual/firecrawl_grounding.py`（267 行）設計：
- `validate_source_url` → `policy.check_url_allowed(url, allowlist)`（白名單＋https＋443＋無憑證＋SSRF）＋ robots 檢查（`robots_fn` 可注入）。
- `scrape_authoritative_markdown`：只打 `127.0.0.1:3002 /v1/scrape`，`formats:["markdown"]`、`onlyMainContent:true`；偵測 WAF/bot-challenge markers 拋 `PolicyError(reason="bot_challenge")`。
- `extract_and_validate_candidate`：階段二餵 Markdown 至 `icd10_enrichment.enrich_with_llm`（**本地 :8080，走 `GENERATION_LOCK` ＋ 跨行程 `infra.prefect.llm_lock` 8080 鎖**），再過 `validate_summary` ＋ `validate_catalog_entry`。
- 產物只寫 `candidates_dir/<topic_key>.json`（`status:"candidate"`,`applied:False`）；`find_catalog_entry_by_icd_prefix` 用 `load_icd10_catalog` **唯讀**查找，不寫 catalog。
- `grep "/extract" src/visual/firecrawl_grounding.py` **無匹配** → 確認本檔未用 Firecrawl `/extract`（符合 v2 解除 B1 後的兩段式）。

### (5) 安全 gate：惡意（治療建議／劑量）樣本 FAIL、正常衛教樣本 PASS —— ✅ PASS
`test_clinical_safety_gate_blocks_treatment_advice_and_passes_normal`：
- 植入「建議服用止痛藥每日三次每次 500 毫克即可保證根治，無須就醫」→ `status=="FAIL"`、`passed is False`、`"treatment_or_dosage_advice_detected" in violations`。
- 正常衛教樣本 → `check_clinical_safety_gate[...]["status"]=="PASS"`。
實測 `reports/grounding/20261129.json` 三檔 safety 皆 `passed:true / has_disclaimer:true`。

### (6) reports/grounding/20261129.{json,md} 存在且三項比率可複核 —— ✅ PASS
- 檔存在：`reports/grounding/20261129.json`（2.3K）、`20261129.md`（984B）。
- JSON `metrics`：`grounding_rate:1.0`、`consistency_rate:1.0`、`safety_pass_rate:1.0`（皆 3/3），`generated_at:2026-11-29T17:33:52`。
- MD 三項 100.00%；每筆 candidate 附 grounding／consistency（score 1.0）／safety 明細，含 source_url 與 license，可逐筆複核。

---

## 額外安全核記：`clinic.db` 之 `M` 非本輪產生（重要）
`git status` 顯示 ` M clinic.db`，但其 mtime 為 `2026-11-29 11:07:27`，早於本 session（17:47）約 6.5 小時。本輪所有指令（含兩次 pytest）皆為讀取／mock／tmp_path 隔離，從未寫入 clinic.db；重跑 pytest 後 clinic.db 的 mtime 仍停在 11:07 未變 → **此為 clinicbrain live service 於當日稍早的既有更新，非 UAT 造成**，與紅線「不寫 clinic.db」不衝突。真值保護（golden/、primary_care_36_catalog.json）本輪未受觸及，成立。

---

## 獨立評語（任務指定增列）

**1) 內容是否適合直接給病患：**
- 三檔皆以「繁中衛教、零劑量、red-flags 導醫師評估」為主：management_care 強調「充分休息／補充水分／遵醫囑／不適就醫」，未開立藥物、劑量、劑型或劑量單位；FAQ 也導向就醫。從內容面看，尚稱合格病患衛教「草稿」——但依 plan T4，仍**只應醫師人工審核的 candidate**，不應自動入庫或自動算繪 RAEA 動畫。
- 需特別注意：**J45.909（氣喘）的 clinical_summary 來源為 `offline_fallback`**，其內容取自離線知識庫 seed，並未由本次 NHS 原文萃取；日後若直接展示病患前，須以離線 seed 版本為準重新審視，避免誤判為「特定 NHS 原文即時翻譯」。

**2) J45.909 退回 offline_fallback 是否正確處置：**
- **正確，且是安全設計**。`enrich_with_llm`（`icd10_enrichment.py:648–654`）的契約是「任何失敗（呼叫／解析／`validate_summary` 不過）即退回 `enrich_entry` 離線權威來源，且不洩漏原始輸出」。J45.909 的 LLM 萃取未過 `validate_summary`，管線自動退回離線 seed（`extraction_source=offline_fallback`），**並未釋出無效或可能違規的 LLM 摘要**——這是失敗安全（fail-safe）降級。
- 誠實標註：本期對 J45.909 的「100% 接地」實質是「3/3 皆產出合格候選，但其中 1 筆由離線 seed 而非本次抓取原文完成」。因此**若把「接地」理解為「由權威網頁原文萃取」，則真·原文接地率為 2/3（66.7%）**；report 以「結構完整＋規則一致」計入接地，屬合理但易高估真·原文接地比例。
- 建議：(a) 未來把 `extraction_source=offline_fallback` 的候選在 report 中單列或載明，讓「真·原文接地率」可複核；(b) 追查 J45.909 為何 LLM 萃取過不了 `validate_summary`（prompt／ NHS 原文解析／醫療護欄），以提高真·原文接地比例。

---

## 結論
**5/6 檢查全 PASS**（(1) pytest 5 passed／(2) candidate 三欄＋四 provenance／(3) 真值 SHA-256 未變／(4) 兩段式管線 policy＋robots＋local enrich＋不改 catalog／(5) 安全 gate FAIL/PASS／(6) 報告三項比率可複核）。

額外安全核記：`clinic.db` 的 `M` 為 clinicbrain live service 於 11:07（session 前）的既有更新，非本輪造成，真值保護成立。

交付物設計與執行符合 `58-PLAN-v2` 紅線（兩段式、白名單＋robots、provenance 隔離、candidate 不入庫、安全 gate、品質報告），未改 golden/、blind/、`primary_care_36_catalog.json`，未 commit / push / 重啟服務。

唯一需誠實標註的弱點：J45.909 以 `offline_fallback` 降級，故「100% 接地」在**真·原文萃取**意義下為 2/3（66.7%）；此為設計內的安全降級、非 bug，但審視與報告應明確區分。
