# Phase 67-07 Plan Check (`67-07-PLANCHECK.md`)

日期：2026-12-07  
審查者：agy（Plan Checker）  
審查範圍：`67-07-PLAN.md`、`src/scraper/distill_pipeline.py`、`src/pageindex/text_harness.py`

## 結論

**PASS**

## 阻斷項（Blockers）

無（0 項）。

## 討論項（Discussion Items）

- **D1（補括號容錯邊界）**：若 LLM 輸出無外層 `[` `]` 但答案內文恰好含 `[`（例如 `[請致電診所確認]`），單純「找不到 `[`」會略過補括號。建議實作時先嘗試原有 `[`..`]` 解析，若失敗或無外層 `[` 開頭再嘗試 `"[" + text[first_brace:last_brace+1] + "]"`，可同時避免誤解析與漏解析。

## 實測檢核

| 檢核項目 | 結果 | 實測證據 |
|---|---|---|
| (a) `_parse_faq_items` 目前行為 | PASS | 實測 `_parse_faq_items('{"question":"q1","answer":"a1"},{"question":"q2","answer":"a2"}')` 回傳 `[]`。 |
| (b) 補括號容錯風險 | PASS（附 D1） | 僅在找不到外層陣列且含 `{...}` 時補括號，失敗仍回傳 `[]`。 |
| (c) `score_faq_answer_alignment` `breakdown` 欄位 | PASS | 計畫已明確對應 `lesson_compliance`、`question_relevance`、`structure_quality`、`penalties`。 |
| (d) 診斷 `conn=None` 不寫入 | PASS | `distill_site_content(..., conn=None)` 僅提煉不寫入任何資料庫。 |
| (e) 正式庫寫入保護 | PASS | 明確禁止寫入正式 `clinic.db`。 |

## 回報

已寫入 `67-07-PLANCHECK.md` 並將回報 Claude（pane `wB:p1`）。
