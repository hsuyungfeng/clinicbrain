# Phase 67-08 Summary (`67-08-SUMMARY.md`)

日期：2026-12-07  
執行者：agy（Executor）  
計畫：`67-08-PLAN.md`（含 `67-08-PLANCHECK.md` D1）

## 變更檔案

- `src/scraper/distill_pipeline.py`：新增 `_official_concept_alignment_ok()`（`relevance >= 0.80` 且 `(0.35*relevance + 0.25*structure)/0.60 >= 0.85`，不計 `lesson_compliance`）；`_accept_faq` 新增 `official: bool = False`，僅於 `source_kind == "official_web"` 時傳入 `official=True`。未修改 `TEXT_ALIGNMENT_THRESHOLD` 常數、長度門檻、禁用詞或 `validate_single_faq`。
- `tests/test_official_edu.py`：新增 `test_official_alignment_rule_and_non_official_unchanged`，驗證 `official=True` 正反例與 `official=False`（預設）行為不變。

## `must_haves` 與風險標註（D1）

- **D1 風險標註**：**判準依 4 筆樣本訂定，有擬合風險，擴大後需持續抽查**（執行中未對門檻做任何事後微調）。
- **單元測試**：`.venv/bin/python -m pytest tests/test_official_edu.py tests/test_tree_gate_visibility.py -q`：**`17 passed in 1.93s`**（commit `a6f265b`）。
- **正式庫保護**：`clinic.db` SHA-256 維持 `4473539f56cd3ab99c90a98b593306903f4b0a1735a3da5e357766952a96721f`（零寫入）。

## 副本三次獨立重跑記錄（`https://ihealth.vghtc.gov.tw/media/758`）

| 次數 | `faq_candidates` | `faq_accepted` | `faq_written` | `errors` |
|---:|---:|---:|---|---|
| 第 1 次 | 0 | 0 | `(0, 0, 0)` | `['faq_llm:bad_response']` |
| 第 2 次 | 0 | 0 | `(0, 0, 0)` | `['faq_llm:bad_response']` |
| 第 3 次 | 0 | 0 | `(0, 0, 0)` | `['faq_llm:bad_response']` |

- `TOTAL_OFFICIAL_WEB_ROWS: 0`（3 次皆因本地 LLM 回傳格式異常記為 `faq_llm:bad_response`，未寫入任何列，如實報告）。

## 回報

已寫入 `67-08-SUMMARY.md` 並將回報 Claude（pane `wB:p1`）。
