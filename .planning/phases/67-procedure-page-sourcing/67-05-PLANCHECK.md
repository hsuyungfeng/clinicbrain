# Phase 67-05 Plan Check (`67-05-PLANCHECK.md`)

日期：2026-12-07  
審查者：agy（Plan Checker）  
審查範圍：`67-05-PLAN.md`、`67-04-SUMMARY.md`、`src/pageindex/llm_client.py`、`src/scraper/distill_pipeline.py`

## 結論

**PASS**

## 阻斷項（Blockers）

無（0 項）。

## 討論項（Discussion Items）

- **D1（`llm_call` 簽章相容性）**：`distill_site_content` 接受自訂 `llm_call: Optional[Callable[[str], str]]`。執行時若直接對所有 `llm` 呼叫 `llm(faq_prompt, sampling=...)`，只接受單一位置參數的 mock（例如 `lambda p: ...`）會拋出 `TypeError`。建議以 `inspect.signature` 檢查或僅於 `llm` 支援 `sampling` keyword 時傳入（預設 `_default_llm` 支援）。

## 實測檢核

| 檢核項目 | 結果 | 實測證據 |
|---|---|---|
| (a) `sampling` 覆寫 `max_tokens` 生效 | PASS | `src/pageindex/llm_client.py` L173 `"max_tokens": 6144`、L177 `payload.update(sampling)`，順序正確可覆寫。 |
| (b) `LLMTruncatedError` 例外處理 | PASS | `LLMTruncatedError`（L75）會被 `distill_site_content` 的 `except Exception` 捕捉並記為 `faq_llm:bad_response`，不崩潰、不寫入。 |
| (c) 測試可執行性 | PASS | `.venv/bin/python -m pytest tests/test_official_edu.py tests/test_tree_gate_visibility.py -q` 可執行。 |
| (d) 非 `official_web` 路徑影響 | PASS | 非 `official_web` 路徑不傳 `sampling`，維持原 `max_tokens=6144` 與提示詞。 |
| 正式庫寫入保護 | PASS | 明確禁止寫入正式 `clinic.db`，僅寫 `scratch/p67_pilot`。 |

## 回報

已寫入 `67-05-PLANCHECK.md` 並將回報 Claude（pane `wB:p1`）。
