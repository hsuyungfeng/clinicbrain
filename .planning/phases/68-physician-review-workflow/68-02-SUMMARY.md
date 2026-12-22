# Phase 68-02 Summary (`68-02-SUMMARY.md`)

日期：2026-12-05  
執行者：agy（Executor）  
計畫：`68-02-PLAN.md`（含 `68-02-PLANCHECK.md` D1）

## 變更檔案

- `src/pageindex/faq_review.py`：`list_faqs` 新增可選 `batch` 與 `source_kind` 參數；依 D1 僅在傳入 `batch` 或 `source_kind` 時採用 `ORDER BY COALESCE(topic_key, '') ASC, id ASC`，未傳入時維持 `ORDER BY id ASC`。
- `scripts/review_faq.py`：`list` 子命令新增 `--batch` 與 `--source-kind`（`platform_generic` / `clinic_own` / `empty`），超過批次上限時於尾端顯示「還有 N 筆待審」。
- `tests/test_review_batching.py`：新增 3 項測試，驗證預設排序不變、`--batch` 依 `topic_key` 穩定排序、`--source-kind` 篩選與「還有 N 筆待審」提示。

## `must_haves` 逐條對照

| `must_haves` | 狀態 | 證據 |
|---|---|---|
| `list` 支援 `--batch N` 依 `topic_key` 排序並提示下一批 | PASS | `test_list_faqs_default_preserves_id_order_and_batch_sorts_by_topic` 與 `test_cli_list_batch_shows_remaining_count` 通過。 |
| `list` 支援 `--source-kind` 篩選 | PASS | `test_list_faqs_source_kind_filter` 通過（`platform_generic` / `clinic_own` / `empty`）。 |
| 批次順序穩定、同主題相鄰、預設不影響既有呼叫端（D1） | PASS | 未傳入 `batch` / `source_kind` 時維持 `ORDER BY id ASC`。 |

## 測試與正式庫保護

- 修正前：`3 failed in 1.80s`。
- 修正後：`tests/test_review_batching.py` + `tests/test_faq_review_log.py`：**`7 passed in 2.14s`**。
- 正式庫 `clinic.db` SHA-256 維持 `9195a41b919ec8a1af844840dcab19ff278ad675afdd00b60bd2683b38af1c09`（零寫入）。

## 回報

已寫入 `68-02-SUMMARY.md` 並將回報 Claude（pane `wB:p1`）。
