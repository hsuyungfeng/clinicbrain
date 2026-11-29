# 59-SUMMARY：萃取失敗記錄原因＋自動重試實作總結

> **執行日期**：2026-11-29 18:11 CST  
> **執行人員**：agy (Executor)  
> **依據計畫**：`/home/hsuyungfeng/DevSoft/clinicbrain/.planning/phases/59-grounding-retry-reason/59-PLAN.md`（59-PLANCHECK PASS）  
> **紅線遵循**：未改變 `enrich_with_llm` 二元組回傳簽章與預設行為；未改 `golden/`、`blind/`、`primary_care_36_catalog.json`、manifest 與 `doctor-toolbox-post/firecrawl/*`；未寫 `clinic.db`／`rag.db`；未 push、未重啟服務。

---

## 執行成果總覽

1. **T1–T2（`src/visual/icd10_enrichment.py` L643–688）**：
   - 於 `enrich_with_llm(entry, llm_call, max_attempts=1, on_attempt_fail=None)` 新增可選參數，維持 `(out, source)` 二元組回傳簽章與預設單次行為不變。
   - 失敗時精細區分 `llm_call_error`、`parse_error` 或 `validate_summary()` 具體 `code`（`summary_schema`/`summary_length`/`arabic_digit`/`forbidden_phrase`/`dosage_or_price`），以 `logger.warning` 記錄 code（不洩漏原文）並呼叫 `on_attempt_fail(code)`。
   - 設定安全防呆重試上限 `max(1, min(int(max_attempts), 5))`；任一次通過即採用並回傳 `"llm"`，全失敗才退回 `enrich_entry` 離線種子（`"offline_fallback"`）。
2. **T3（`src/visual/firecrawl_grounding.py` + `scripts/eval_grounding_quality.py`）**：
   - 於 `firecrawl_grounding._build_grounded_prompt()` 末端加上：「`嚴禁出現「根治／保證／百分之」等療效保證字樣，數字一律用中文。`」（不動共享 `build_llm_prompt()`）。
   - `extract_and_validate_candidate()` 預設以 `max_attempts=3` 呼叫 `enrich_with_llm`，收集失敗 code 並寫入候選檔新欄位 `fallback_reason`（成功為 `None`）。
   - `eval_grounding_quality.py` 新增統計 `llm_grounded_count`、`fallback_count` 與 `llm_grounding_rate`（「真·原文接地率」），並於 Markdown 明細表呈現 `萃取來源 (fallback_reason)`。
3. **T4 單元測試與回歸驗證（36 passed in 12.56s）**：
   - 新增 5 項單元測試於 `tests/test_firecrawl_grounding.py`（全部 mock）：前失敗後成功回 `llm`、全失敗回 `offline_fallback` 且記錄失敗 code、候選 `fallback_reason` 寫入、報告區分 `llm` vs `offline_fallback` 計數、強化 prompt 隔離性。
   - 連同既有 `tests/test_icd10_primary_care.py`（26 項回歸）與 `tests/test_firecrawl_grounding.py`（10 項），**36 項全數通過**。
4. **`J45.909` (`max_attempts=3`) 實跑驗收**：
   - 實際呼叫 `127.0.0.1:3002/v1/scrape`（`https://www.nhs.uk/conditions/asthma/`）＋本地 `:8080` LLM：
     - 結果：`J45.909 result: llm fallback_reason: None`
   - 重跑 `scripts/eval_grounding_quality.py` 更新報告 `reports/grounding/20261129.{json,md}`：
     - 候選總數：3 筆
     - 接地率：**100.00%（3/3）**
     - **真·原文接地率（`llm`）**：**100.00%（3/3，離線備援 `offline_fallback`：0 筆）**
     - 規則一致性：**100.00%（3/3）**
     - 臨床安全 Gate 通過率：**100.00%（3/3）**

---

## 改動檔案與 Hash 不變性核對

* **`git diff --stat`（僅涉及允許檔）**：
  - `src/visual/icd10_enrichment.py`（+54 / -13 含其他檔合計：+232 / -13）
  - `src/visual/firecrawl_grounding.py`
  - `scripts/eval_grounding_quality.py`
  - `tests/test_firecrawl_grounding.py`
* **不變性 Hash 驗證**：
  - `data/icd10/primary_care_36_catalog.json`：`2c0c5d8f525fb1da344c5e348e028b20ae501752afea78e3b5d226beed5eb726`（**不變**）
  - `data/visual/golden/tree_blueprints_49.json`：`c793cc354fcb9ed6e8e94914fbfcfe6b553928c37b6a2706c6ac83df4d128402`（**不變**）
