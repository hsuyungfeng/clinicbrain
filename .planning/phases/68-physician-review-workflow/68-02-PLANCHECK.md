# Phase 68 Plan 02 Plan Check (`68-02-PLANCHECK.md`)

日期：2026-12-05  
審查者：agy（Plan Checker）  
審查範圍：`68-02-PLAN.md`、`68-01-SUMMARY.md`、`68-RESEARCH.md`、`scripts/review_faq.py`、`src/pageindex/faq_review.py`

## 結論

**PASS**

## 阻斷項（Blockers）

無（0 項）。

## 討論項（Discussion Items）

- **D1（排序變更相容性）**：`list_faqs` 目前為 `ORDER BY id ASC`，`68-02-PLAN.md` 要求改為 `(topic_key, id)` 穩定排序。執行時建議確認既有呼叫端（共 8 處匹配，其中 6 處在 `tests/`）是否依賴 `ORDER BY id ASC`；若僅在 `batch` 啟用時或統一改為 `ORDER BY COALESCE(topic_key, ''), id ASC`，須跑既有 `review` 相關測試確認無回歸。

## 實測檢核

| 檢核項目 | 結果 | 實測證據 |
|---|---|---|
| (a) `list_faqs` 簽章與呼叫端相容性 | PASS（附 D1） | `grep -rn "list_faqs(" src scripts tests` 共 **8 處**；`batch` 與 `source_kind` 作為可選 keyword 參數不破壞既有呼叫端。 |
| (b) `metadata` JSON `source_kind` 可查詢性 | PASS | 於 `scratch/p68_review/clinic.db`（`mode=ro`）實測 `json_extract(metadata, '$.source_kind')` 可用（回傳 `(1623, 0)`）。 |
| (c) 測試指令可執行性 | PASS | `.venv/bin/python -m pytest`（`pytest 9.2.0`）可執行。 |
| (d) 正式庫寫入保護 | PASS | 計畫明確禁止寫入正式 `clinic.db`，僅讀副本。 |

## 回報

已寫入 `68-02-PLANCHECK.md` 並將回報 Claude（pane `wB:p1`）。
