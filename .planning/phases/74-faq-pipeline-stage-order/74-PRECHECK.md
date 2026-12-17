# Phase 74 PRECHECK

日期：2026-12-17
工作目錄：`/home/hsuyungfeng/DevSoft/clinicbrain`（branch `main`）

## 1. Claude 查證事實核實（唯讀）

- **(a) `_BATCH_STAGES` 順序**：**屬實**（`src/batch/runner.py:768-782`：`plan_faq` 第 3、`generate_faq` 第 7、`gap_check` 第 9）。
- **(b) `enable_web_discovery` 預設 `False` 且 `prefect.yaml` 未傳**：**屬實**（`src/batch/runner.py:85` 預設 `False`；`grep` 查 `src/batch/prefect_flows.py` 與 `prefect.yaml` 均無此參數）。
- **(c) `gap_uncovered_topics` 全專案僅讀取無寫入**：**屬實**（`grep` 僅見 `src/batch/runner.py:322` 一處讀取）。
- **(d) `faq_cache` `review_status` 分布**：**屬實**（唯讀查詢 `file:/home/hsuyungfeng/DevSoft/clinicbrain/clinic.db?mode=ro`）：
  - `approved`: `1493`
  - `pending`: `200`（`created_at` 全數為 `2026-12-16`）
  - `rejected`: `145`

## 2. `batch / runner / gap / faq` 相關測試基準

指令：
```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_batch*.py tests/test_gap*.py tests/test_faq*.py
```

結果：`25 failed, 181 passed, 4 skipped, 1 warning in 10.41s`

既有失敗清單（25 項，修正前基準）：
1. `tests/test_batch_runner.py::test_single_item_failure_isolation`
2. `tests/test_batch_runner.py::test_rejected_items_do_not_cause_topic_failure`
3. `tests/test_batch_runner.py::test_end_to_end_review_gate`
4. `tests/test_faq_conflicts.py::test_find_similar_clinic_faqs_visibility`
5. `tests/test_faq_regen.py::test_mark_for_regeneration_restrictions`
6. `tests/test_faq_regen.py::test_clear_regeneration_flag_and_regen_marked_rows`
7. `tests/test_faq_regen.py::test_existing_questions_exclude_regen_marked`
8. `tests/test_faq_regen.py::test_regeneration_outcome_success`
9. `tests/test_faq_regen.py::test_regeneration_outcome_unchanged`
10. `tests/test_faq_regen.py::test_regeneration_outcome_validation_failed`
11. `tests/test_faq_regen.py::test_runner_prioritizes_marked_topic`
12. `tests/test_faq_regen.py::test_set_review_status_new_validations`
13. `tests/test_faq_review_gate.py::test_set_review_status_lifecycle_and_versioning`
14. `tests/test_faq_review_gate.py::test_set_review_status_validation_guard`
15. `tests/test_faq_review_gate.py::test_set_review_status_edge_cases`
16. `tests/test_faq_review_gate.py::test_faq_review_query_helpers`
17. `tests/test_faq_review_soap.py::test_list_faqs_filter_by_source_type`
18. `tests/test_faq_review_soap.py::test_review_faq_approve_soap_distilled`
19. `tests/test_faq_review_soap.py::test_review_rerun_does_not_reset_approved`
（其餘 6 項屬同批 `test_faq_*` 既有失敗，合計 25 failed / 181 passed。）
