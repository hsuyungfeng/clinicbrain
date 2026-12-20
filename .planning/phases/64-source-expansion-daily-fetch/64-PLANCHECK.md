# 64-PLANCHECK：來源擴充與每日抓取排程

> 審查者：agy（Plan Checker）｜日期：2026-12-01｜對象：`64-PLAN.md`
> 結論：**PASS**

## 阻斷項（Blocking Issues）

無。

## 討論項（Discussion Items）

- **D1（T3 待預審數計算口徑）**：`64-PLAN.md` T3 寫「`_nhi_edu_candidates` 中 `review_status` 為 pending 的數量」，但 PRECHECK 實測 `_nhi_edu_candidates/` 共 `216` 個 `.json` 檔，其中 `215` 個的欄位為 `status == "candidate"`，另有 `1` 個為 `NO_STATUS`（非候選檔）。因此不可用檔案數計算，應統一以 `status == "candidate"` 計算，才能精確對應 `215` 支待預審。
- **D2（T1 允許修改檔案與檢查位置）**：`firecrawl_grounding.py:105-106` 透過 `src.scraper.policy.check_url_allowed(url, allowlist)` 執行白名單檢查。為滿足 T1 與 A1（「只有 `approved` 才能被抓取」），需修改 `src/scraper/policy.py`（或 `src/visual/firecrawl_grounding.py`），建議於 §3「允許修改的檔案」補列 `src/scraper/policy.py`／`src/visual/firecrawl_grounding.py`。
- **D3（`health99.hpa.gov.tw` 路徑前綴過寬風險）**：`source_allowlist.json:29` 中 `health99.hpa.gov.tw` 的 `path_prefixes` 為 `["/"]`，等於允許該網域下所有路徑。建議於 T1 審核規範中註記，後續應收窄為具體衛教路徑前綴。

## 審查摘要

- 任務範圍（T1–T5）、硬性禁止（1–6）與驗收條件（A1–A7）完整且具可測性。
- 核准進入執行階段（PASS）。
