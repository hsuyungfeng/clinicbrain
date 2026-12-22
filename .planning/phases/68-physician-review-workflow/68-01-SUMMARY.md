# Phase 68-01 Summary (`68-01-SUMMARY.md`)

日期：2026-12-05  
執行者：agy（Executor）  
計畫：`68-01-PLAN.md`（revision 2）

## 變更檔案

- `src/db/clinic_schema.sql`：新增 `faq_review_log` 表（`CREATE TABLE IF NOT EXISTS`）。
- `src/pageindex/faq_review.py`：新增 `get_review_physician()`（讀取 `REVIEW_PHYSICIAN` 環境變數，未設定即拋 `RuntimeError`）；`set_review_status()` 與 `batch_review_faqs()` 於同一交易內寫入 `faq_review_log`。
- `src/api/routes/admin/faq_review.py`：`approve_admin_faq` 與 `reject_admin_faq` 捕捉 `RuntimeError` 回 HTTP 503；`reject_admin_faq` 接受可選 JSON `reason`（缺省為空字串）。
- `scripts/review_faq.py`：`reject` 子命令新增 `--reason`（必填）；`approve` 與 `reject` 共用 `set_review_status` 檢查點。
- `tests/test_faq_review_log.py`：新增 4 項測試（`REVIEW_PHYSICIAN` 未設定拒絕、固定審核者紀錄寫入含 `batch_review_faqs`、CLI `reject` 缺 `--reason` 非零碼、LLM 路徑不可核准）。

## `must_haves` 逐條對照

| `must_haves` | 狀態 | 證據 |
|---|---|---|
| 審核者由 `REVIEW_PHYSICIAN` 決定；網頁與 CLI 共用 `set_review_status` | PASS | `get_review_physician()` 讀取環境變數；`admin/faq_review.py`、`batch_review_faqs`、`review_faq.py` 皆呼叫 `set_review_status`。 |
| 每次 approve/reject 寫入 `faq_review_log` 且與 `faq_cache` 同交易 | PASS | `test_approve_and_reject_write_audit_log_with_fixed_reviewer` 通過。 |
| CLI `reject` 必填 `--reason`；網頁 `reject` 接受可選 `reason` | PASS | `test_cli_reject_requires_reason` 通過。 |
| `REVIEW_PHYSICIAN` 未設定時拒絕執行 | PASS | `test_review_rejected_when_physician_unset` 通過。 |
| LLM 路徑無法設為 `approved` | PASS | `test_llm_pipeline_cannot_set_approved` 通過。 |
| 既有 API 與狀態機相容（D2） | PASS | `REVIEW_PHYSICIAN='徐醫師' .venv/bin/python -m pytest tests/test_admin_api.py -q`：**`12 passed in 3.40s`**。 |

## 已知殘餘缺口

- 網頁後台 `POST /api/v1/admin/review/faqs/{faq_id}/reject` 的 `reason` 為可選欄位：前端 `src/web/static/app.js` 目前未送出原因，網頁駁回會留下空字串紀錄（`reason_missing`）。

## 正式庫保護

- `clinic.db` SHA-256 執行前後皆為 `9195a41b919ec8a1af844840dcab19ff278ad675afdd00b60bd2683b38af1c09`（零寫入）。

## 回報

已寫入 `68-01-SUMMARY.md` 並將回報 Claude（pane `wB:p1`）。
