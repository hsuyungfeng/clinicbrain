# Phase 67-10 唯讀診斷報告 (`67-10-DIAGNOSTIC.md`)

日期：2026-12-07  
對象：`https://ihealth.vghtc.gov.tw/media/758`（`official_web` 路徑，`conn=None` 唯讀診斷）  
正式庫 `clinic.db` SHA-256：`4473539f56cd3ab99c90a98b593306903f4b0a1735a3da5e357766952a96721f`（零寫入）

## 1. 連續 5 次唯讀實跑記錄

| 次數 | 結果類型 | `finish_reason` | `completion_tokens` | `reasoning_len` | `content_len` | `elapsed_seconds` | `faq_candidates` | `faq_accepted` |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 1 | `LLMTruncatedError` | `length` | 6144 | 11581 | **0** | 231.45 | 0 | 0 |
| 2 | `LLMTruncatedError` | `length` | 6144 | 11524 | **0** | 223.60 | 0 | 0 |
| 3 | `LLMTruncatedError` | `length` | 6144 | 10519 | **0** | 235.16 | 0 | 0 |
| 4 | `LLMTruncatedError` | `length` | 6144 | 11287 | **0** | 225.53 | 0 | 0 |
| 5 | `LLMTruncatedError` | `length` | 6144 | 11588 | **0** | 208.22 | 0 | 0 |

## 2. 根因判定

- **根因確認**：**(a) 思考內容佔滿 `max_tokens`（5 / 5 次）**。
- **證據**：5 次皆為 `reasoning_len` 10,519–11,588 字元、`content_len = 0`，且 `completion_tokens = 6144`（非 `OFFICIAL_MAX_TOKENS = 4096`），證實 `_default_llm(prompt)` 因僅接受單一位置參數，`inspect.signature(_default_llm)` 判定不支援 `sampling`，導致 `enable_thinking=False` 與 `max_tokens=4096` 實際上未傳入 `local_llm_call`。

## 3. 建議 67-11 修正方向（待 Claude 核可後執行）

- 讓 `_default_llm(prompt: str, *, sampling: Optional[dict] = None)` 支援 `sampling` keyword 並轉傳給 `local_llm_call(prompt, timeout=420, sampling=sampling)`。
- 預期效果：真正關閉思考（`reasoning_chars=0`），大幅縮短生成時間（遠低於 420s 逾時），且對品質閘門影響為零。
