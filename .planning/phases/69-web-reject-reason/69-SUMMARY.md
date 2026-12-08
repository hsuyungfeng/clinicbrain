# Phase 69 Summary (`69-SUMMARY.md`)

日期：2026-12-05  
執行者：agy（Executor）  
計畫：`69-PLAN.md`（含 `69-PLANCHECK.md` D1、D2）

## 變更檔案

- `src/api/routes/admin/faq_review.py`：新增 `_validate_reject_reason()`（去除前後空白後長度至少 4 字元，否則回 HTTP 400）；單筆 `reject_admin_faq` 與批次 `batch_admin_review`（`action == "reject"`）皆強制驗證並傳入 `reason`。
- `src/web/static/app.js`：新增 `promptRejectReason()` 必填表單（空白或 `< 4` 字時停用送出按鈕）；`processReview` 與 `runBatch` 於 `reject` 時開啟表單並將 `reason` 放進 JSON body 送出；批次駁回顯示筆數確認。
- `tests/test_admin_api.py`：更新 `reject` 測試補上合法 `reason`，並新增 `< 4` 字回傳 HTTP 400 之驗證。

## `must_haves` 逐條對照

| `must_haves` | 狀態 | 證據 |
|---|---|---|
| 後端單筆與批次 `reject` 強制 `reason`（去空白 ≥ 4 字），不符回 400 | PASS | `_validate_reject_reason()` 與 `test_admin_api.py` 400 斷言通過。 |
| 批次駁回同一交易、不部分寫入 | PASS | `batch_admin_review` 於呼叫 `batch_review_faqs` 前即驗證 `reason`，失敗整批拒絕。 |
| 前端 `app.js` 單筆與批次駁回開啟必填表單並帶 `reason` 送出 | PASS | `promptRejectReason()`、`processReview()`、`runBatch()` 已實作（`approve` 行為不變）。 |
| 最短長度 4 字元（D2） | PASS | 沿用預設 4 字元，已明確標示為待確認項目。 |

## 測試與正式庫保護

- `REVIEW_PHYSICIAN='徐醫師' .venv/bin/python -m pytest tests/test_admin_api.py tests/test_faq_review_log.py tests/test_review_batching.py -q`：**`19 passed, 1 warning in 4.07s`**。
- 正式庫 `clinic.db` SHA-256 執行前後皆為 `c57e295ec038967f3047484f4dfda77cbf14b30d59abb29bfcd5ab0199ce5b73`（零寫入）。

## 回報

已寫入 `69-SUMMARY.md` 並將回報 Claude（pane `wB:p1`）。
