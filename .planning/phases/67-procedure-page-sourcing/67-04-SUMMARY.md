# Phase 67-04 Summary (`67-04-SUMMARY.md`)

日期：2026-12-07  
執行者：agy（Executor）  
計畫：`67-04-PLAN.md`

## 變更檔案

- `src/scraper/distill_pipeline.py`：新增 `FAQ_PROMPT_TEMPLATE_CONCEPT`（概念衛教焦點：是什麼、常見症狀、一般照護、何時就醫，150–300 字，只用原文詞彙，不含手術步驟與療效/價格）；於 `distill_site_content` 僅在 `is_general and source_kind == "official_web"` 時使用此提示詞，未修改任何品質閘門或對齊門檻。
- `tests/test_official_edu.py`：新增 `test_concept_prompt_branch_and_gate_constants_unchanged`，驗證提示詞分支與閘門常數未變（`FAQ_MIN_CHARS == 100`、`TEXT_ALIGNMENT_THRESHOLD == 0.85`、`FAQ_LENGTH_MIN == 150`）。

## `must_haves` 與測試對照

| 項目 | 狀態 | 證據 |
|---|---|---|
| 只有 `source_kind == 'official_web'` 使用概念提示詞；其他路徑不變 | PASS | `test_concept_prompt_branch_and_gate_constants_unchanged` 通過。 |
| 品質閘門與對齊門檻未修改 | PASS | `FAQ_MIN_CHARS`、`TEXT_ALIGNMENT_THRESHOLD`、`FAQ_LENGTH_MIN/MAX`、`_accept_faq`、`validate_single_faq` 均未改動（commit `43d72b5`）。 |
| 單元測試 | PASS | `.venv/bin/python -m pytest tests/test_official_edu.py tests/test_tree_gate_visibility.py -q`：**`14 passed in 1.91s`**。 |
| 正式庫 `clinic.db` sha256 保護 | PASS | 前後皆為 `4473539f56cd3ab99c90a98b593306903f4b0a1735a3da5e357766952a96721f`（零寫入）。 |

## 副本三次獨立重跑記錄（`https://ihealth.vghtc.gov.tw/media/758`）

| 次數 | `faq_candidates` | `faq_accepted` | `faq_written` | `errors` |
|---:|---:|---:|---|---|
| 第 1 次 | 8 | 0 | `(0, 0, 0)` | `[]` |
| 第 2 次 | 6 | 0 | `(0, 0, 0)` | `[]` |
| 第 3 次 | 5 | 0 | `(0, 0, 0)` | `[]` |

- **抽查結論**：3 次獨立重跑共產生 19 筆候選，但通過既有嚴格品質/對齊閘門的筆數均為 **0 筆**（未寫入 `pending`，故無通過內容可抽查）。依規範不得為提高通過率而放寬任何門檻，如實報告。

## 回報

已寫入 `67-04-SUMMARY.md` 並將回報 Claude（pane `wB:p1`）。
