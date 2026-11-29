# 59-PRECHECK：enrich_with_llm 介面相容性與鎖風險實測報告

> **實測日期**：2026-11-29 18:06 CST  
> **實測人員**：agy (Plan Checker)  
> **工作目錄**：`/home/hsuyungfeng/DevSoft/clinicbrain`  
> **操作原則**：嚴格唯讀實測，不改程式、不寫 DB、不實跑大量 LLM。

---

## 1. `enrich_with_llm` 現行簽章與 L640–661 fallback 區塊

* **現行定義**（`src/visual/icd10_enrichment.py` L640–661）：
  ```python
  def enrich_with_llm(
      entry: dict[str, Any],
      llm_call: Callable[[str], str],
  ) -> tuple[dict[str, Any], str]:
  ```
* **現狀**：L648–654 以單一 `try ... except Exception:` 同時包住 `llm_call()`、`parse_llm_summary()` 與 `validate_summary()`；失敗時一律退回 `enrich_entry(entry), "offline_fallback"`，導致具體失敗原因（逾時、JSON 格式錯或 `validate_summary` code）被丟棄。

## 2. 三個呼叫端與既有測試相容性確認

經 `rg` 檢索全專案，`enrich_with_llm` 共有以下 3 個呼叫端：
1. `src/visual/firecrawl_grounding.py:215`：`enriched_entry, extraction_source = enrich_with_llm(entry, _grounded_caller)`
2. `scripts/enrich_icd10_primary_care.py:58`：`item, origin = enrich_with_llm(entry, _local_llm)`
3. `tests/test_icd10_primary_care.py:278, 290, 293, 297`：皆採 `out, origin = enrich_with_llm(entry, ...)` 二元組解包。

* **結論**：新增可選參數 `on_attempt_fail=None` 與 `max_attempts=1`（維持回傳 `(entry, source)` 二元組不變）對三個既有呼叫端與測試 **100% 向後相容**。

## 3. `validate_summary` 回傳 `code` 清單（L551–569）

| Code | 觸發條件 |
| :--- | :--- |
| `"summary_schema"` | 非 dict 或鍵集合不等於 `SUMMARY_KEYS` |
| `"summary_length"` | 值非 str 或字數超出 `12..160` 範圍 |
| `"arabic_digit"` | 含阿拉伯數字 `0-9` |
| `"forbidden_phrase"` | 含禁詞：`保證`、`根治`、`百分之`、`絕對有效`、`一定能` |
| `"dosage_or_price"` | `validate_single_faq(..., check_dosage=True)` 檢出劑量／處方／價格 |
| `"ok"` | 全數通過 |

* `enrich_with_llm` 內部需額外區分兩類前置失敗 code：`llm_call_error`（呼叫異常）與 `parse_error`（JSON 解析或鍵提取異常）。

## 4. `GENERATION_LOCK` / `:8080` 鎖重試佔用風險

* `firecrawl_grounding._default_locked_llm_call` 是在單次 `llm_call(prompt)` 內部取得 `GENERATION_LOCK` 與 `/tmp/local_llm_8080.lock`。
* 若 `max_attempts=3`，每次失敗即立即釋放鎖，讓其他高優先線上請求（如病人端即時諮詢）有機會在兩次重試間隙插入，**不會發生長時間連續鎖死 `:8080` 之風險**（惟仍應對 `max_attempts` 設安全上限）。

## 5. `scripts/eval_grounding_quality.py` 擴充方式

* 候選檔已包含 `extraction_source`（`"llm"` / `"offline_fallback"`），T3 新增 `fallback_reason`（失敗 code 或 `None`）。
* `evaluate_all_candidates()` 可直接統計 `llm_grounded_count`、`fallback_count` 與 `llm_grounding_rate`（真·原文接地率），並在 Markdown 報告明細表中補充 `萃取來源 (llm / fallback_reason)` 欄。
