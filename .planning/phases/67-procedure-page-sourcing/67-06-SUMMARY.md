# Phase 67-06 Summary (`67-06-SUMMARY.md`)

日期：2026-12-07  
執行者：agy（Executor）  
計畫：`67-06-PLAN.md`

## 變更檔案

- `src/scraper/distill_pipeline.py`：`OFFICIAL_MAX_TOKENS` 由 `1536` 調整為 `4096`，並在 `official_web` 呼叫處傳入 `sampling={"max_tokens": 4096, "chat_template_kwargs": {"enable_thinking": False}}`（仍以 `inspect.signature` 檢查）。未修改任何品質閘門或對齊門檻。
- `tests/test_official_edu.py`：更新斷言驗證 `enable_thinking=False` 與 `max_tokens=4096`。

## `must_haves` 與測試對照

| 項目 | 狀態 | 證據 |
|---|---|---|
| 僅 `official_web` 傳入 `enable_thinking=False` 與 `max_tokens=4096` | PASS | `tests/test_official_edu.py` + `tests/test_tree_gate_visibility.py`：**`15 passed in 1.94s`**（commit `2ff21c0`）。 |
| 品質閘門與對齊門檻未修改 | PASS | `git diff` 未含任何閘門常數或函式變更。 |
| 正式庫 `clinic.db` sha256 保護 | PASS | 前後皆為 `4473539f56cd3ab99c90a98b593306903f4b0a1735a3da5e357766952a96721f`（零寫入）。 |

## 副本三次獨立重跑記錄（`https://ihealth.vghtc.gov.tw/media/758`）

| 次數 | 是否截斷 / 錯誤 | `faq_candidates` | `faq_accepted` | `faq_written` |
|---:|---|---:|---:|---|
| 第 1 次 | 無（`errors: []`） | 4 | 0 | `(0, 0, 0)` |
| 第 2 次 | 無（`errors: []`） | 4 | 0 | `(0, 0, 0)` |
| 第 3 次 | `faq_llm:bad_response` | 0 | 0 | `(0, 0, 0)` |

- **說明**：關閉思考並提高至 4096 後，前兩次已穩定產出 4 筆候選（不再觸發截斷），但通過既有嚴格品質/對齊閘門的筆數仍為 **0 筆**，如實報告，未放寬任何門檻。

## 回報

已寫入 `67-06-SUMMARY.md` 並將回報 Claude（pane `wB:p1`）。
