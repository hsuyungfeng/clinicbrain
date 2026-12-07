# Phase 67-09 唯讀診斷報告 (`67-09-DIAGNOSTIC.md`)

日期：2026-12-07  
對象：`https://ihealth.vghtc.gov.tw/media/758`（`official_web` 路徑，`conn=None` 唯讀診斷）  
正式庫 `clinic.db` SHA-256：`4473539f56cd3ab99c90a98b593306903f4b0a1735a3da5e357766952a96721f`（零寫入）

## 1. 連續 5 次唯讀實跑記錄

| 次數 | 結果類型 | `faq_candidates` | `faq_accepted` | 拒絕代碼 | 錯誤 (`errors`) |
|---:|---|---:|---:|---|---|
| 1 | LLM 例外 | 0 | 0 | `[]` | `['faq_llm:bad_response']` |
| 2 | LLM 例外 | 0 | 0 | `[]` | `['faq_llm:bad_response']` |
| 3 | **解析成功** | 4 | **3** | `['alignment']` | `[]` |
| 4 | LLM 例外 | 0 | 0 | `[]` | `['faq_llm:bad_response']` |
| 5 | LLM 例外 | 0 | 0 | `[]` | `['faq_llm:bad_response']` |

## 2. `scratch/p67_diag/parse_failures.jsonl` 根因分類（共 4 筆）

| 根因分類 | 次數 | 樣本證據 |
|---|---:|---|
| `LLMTruncatedError`（本地 LLM 輸出達上限截斷） | **4** | `error_type=LLMTruncatedError, raw_len=0, head=''`（4/4 全數為 `LLMTruncatedError`，非 JSON 格式變異） |
| `empty_parse`（非 JSON / 格式變異） | 0 | — |

## 3. 單元測試

- `.venv/bin/python -m pytest tests/test_official_edu.py tests/test_tree_gate_visibility.py -q`：**`18 passed in 1.99s`**。

## 回報

已寫入 `67-09-DIAGNOSTIC.md` 並將回報 Claude（pane `wB:p1`）。
