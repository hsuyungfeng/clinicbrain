# Phase 67-05 Summary (`67-05-SUMMARY.md`)

日期：2026-12-07  
執行者：agy（Executor）  
計畫：`67-05-PLAN.md`（含 `67-05-PLANCHECK.md` D1）

## 變更檔案

- `src/scraper/distill_pipeline.py`：新增 `OFFICIAL_MAX_TOKENS = 1536`（限制官方概念衛教單次輸出上限），`FAQ_PROMPT_TEMPLATE_CONCEPT` 改為「3 至 5 筆」，並以 `inspect.signature(llm)` 檢查支援 `sampling` 時才傳入（D1）。未修改任何品質閘門、對齊門檻或禁用詞。
- `tests/test_official_edu.py`：新增 `test_official_web_item_cap_sampling_and_truncated_error`，驗證「3 至 5 筆」提示詞、`sampling={"max_tokens": OFFICIAL_MAX_TOKENS}`、單參數 mock 相容性（D1）及 `LLMTruncatedError` 捕捉為 `faq_llm` 錯誤且不寫入。

## `must_haves` 與測試對照

| 項目 | 狀態 | 證據 |
|---|---|---|
| `official_web` 提示詞要求「3 至 5 筆」與 `max_tokens=1536` | PASS | `test_official_web_item_cap_sampling_and_truncated_error` 通過；`tests/test_official_edu.py` + `tests/test_tree_gate_visibility.py`：**`15 passed in 1.92s`**（commit `6bccb47`）。 |
| `LLMTruncatedError` 被捕捉為 `faq_llm` 錯誤且不寫入 | PASS | 單元測試與副本 3 次實跑皆驗證不崩潰、不寫入。 |
| 品質閘門與對齊門檻未修改 | PASS | `git diff` 未含任何閘門常數或函式變更。 |
| 正式庫 `clinic.db` sha256 保護 | PASS | 前後皆為 `4473539f56cd3ab99c90a98b593306903f4b0a1735a3da5e357766952a96721f`（零寫入）。 |

## 副本三次獨立重跑記錄（`https://ihealth.vghtc.gov.tw/media/758`）

| 次數 | 是否截斷 / 錯誤 | `faq_candidates` | `faq_accepted` | `faq_written` |
|---:|---|---:|---:|---|
| 第 1 次 | `faq_llm:bad_response`（`LLMTruncatedError`） | 0 | 0 | `(0, 0, 0)` |
| 第 2 次 | `faq_llm:bad_response`（`LLMTruncatedError`） | 0 | 0 | `(0, 0, 0)` |
| 第 3 次 | `faq_llm:bad_response`（`LLMTruncatedError`） | 0 | 0 | `(0, 0, 0)` |

- **說明**：`OFFICIAL_MAX_TOKENS = 1536` 對本地推理模型（含思考過程）過小，3 次皆觸發 `LLMTruncatedError` 並被安全捕捉為 `faq_llm:bad_response`，未寫入任何內容。如實報告，未放寬任何門檻。

## 回報

已寫入 `67-05-SUMMARY.md` 並將回報 Claude（pane `wB:p1`）。
