# Phase 75 TEST

日期：2026-12-17
執行者：Hermes（Tester）
工作目錄：`/home/hsuyungfeng/DevSoft/clinicbrain`
環境：`.venv/bin/python`（cpython-3.12）
備註：本檔僅記錄測試執行結果，不下「是否通過驗收」之結論；驗收由 Claude 負責。

## 指令 (1)：Phase 75 新測試

```bash
cd /home/hsuyungfeng/DevSoft/clinicbrain && /home/hsuyungfeng/DevSoft/clinicbrain/.venv/bin/python -m pytest tests/test_phase75_placeholder_autofill.py -q -p no:cacheprovider
```

- 結果：**3 passed**
- 通過數：3
- 失敗數：0
- 失敗項目：無
- 耗時：1.18s

完整結尾輸出：

```text
...                                                                      [100%]
3 passed in 1.18s
```

## 指令 (2)：batch / gap / faq / answer 相關既有測試

```bash
cd /home/hsuyungfeng/DevSoft/clinicbrain && REVIEW_PHYSICIAN=測試醫師 /home/hsuyungfeng/DevSoft/clinicbrain/.venv/bin/python -m pytest tests/test_batch*.py tests/test_gap*.py tests/test_faq*.py tests/test_answer*.py -q -p no:cacheprovider
```

- 結果：**9 failed, 232 passed, 4 skipped, 1 warning**
- 通過數：232
- 失敗數：9
- 耗時：15.24s

失敗項目（9 項）：

1. `tests/test_batch_runner.py::test_dry_run_mode`
2. `tests/test_batch_runner.py::test_llm_unavailable_midway`
3. `tests/test_batch_runner.py::test_resource_limits_and_no_starvation`
4. `tests/test_batch_runner.py::test_single_item_failure_isolation`
5. `tests/test_batch_runner.py::test_rejected_items_do_not_cause_topic_failure`
6. `tests/test_batch_runner.py::test_end_to_end_review_gate`
7. `tests/test_faq_regen.py::test_runner_prioritizes_marked_topic`
8. `tests/test_faq_review_gate.py::test_faq_review_query_helpers`
9. `tests/test_faq_review_soap.py::test_list_faqs_filter_by_source_type`

完整結尾輸出（short test summary）：

```text
=========================== short test summary info ============================
FAILED tests/test_batch_runner.py::test_dry_run_mode - AssertionError: assert...
FAILED tests/test_batch_runner.py::test_llm_unavailable_midway - AssertionErr...
FAILED tests/test_batch_runner.py::test_resource_limits_and_no_starvation - A...
FAILED tests/test_batch_runner.py::test_single_item_failure_isolation - Asser...
FAILED tests/test_batch_runner.py::test_rejected_items_do_not_cause_topic_failure
FAILED tests/test_batch_runner.py::test_end_to_end_review_gate - AssertionErr...
FAILED tests/test_faq_regen.py::test_runner_prioritizes_marked_topic - Assert...
FAILED tests/test_faq_review_gate.py::test_faq_review_query_helpers - assert ...
FAILED tests/test_faq_review_soap.py::test_list_faqs_filter_by_source_type - ...
9 failed, 232 passed, 4 skipped, 1 warning in 15.24s
```

完整原始輸出已存於 `/tmp/phase75_test2.log`。

## 指令 (3)：全套回歸 — TIMEOUT 未完成

```bash
cd /home/hsuyungfeng/DevSoft/clinicbrain && REVIEW_PHYSICIAN=測試醫師 /home/hsuyungfeng/DevSoft/clinicbrain/.venv/bin/python -m pytest tests/ -q -p no:cacheprovider --continue-on-collection-errors
```

- 結果：**TIMEOUT 未完成**
- 逾時秒數：601.8s（前景 600s 上限截斷）
- 卡住位置：`tests/test_real_llm_batch.py::test_real_llm_tree_rebuild`
- 原因：本地 LLM 資源互等（該測試呼叫本地 `:8080` llama-server）
- 處置：該 pytest 行程已由 Claude 停止，第三條指令由 Claude 接手重跑
- 通過數／失敗數：無（未完成，不記錄）

中斷前最後可見進度（`/tmp/phase75_test3.log` 結尾）：

```text
FFF..................................................................... [ 64%]
....F................................................................... [ 67%]
...................
```

## 與 PRECHECK 基準之比對

PRECHECK 基準（修正前，指令 (3)）：`41 failed, 2269 passed, 46 skipped, 3 errors in 282.88s`。

- 本次指令 (3) 未跑完（TIMEOUT），**無法進行逐項基準比對**；新增失敗／減少失敗清單待 Claude 接手重跑完成後補列。
- 指令 (2) 之 9 項失敗是否皆為既有失敗：PRECHECK 僅記載「`test_batch*.py`/`test_gap*.py`/`test_faq*.py` 等既有失敗」之概述，未附逐項清單，故本檔不判定新舊，僅如實列出。

## 測試員備註（僅供根因分析參考，非結論）

- 指令 (3) 中斷時，另一 pytest 行程（非本測試員發起）之隔離複本日誌顯示 `test_real_llm_tree_rebuild` 之 autofill 階段正以真實 LLM 逐筆處理 `faq_cache` 中 200 筆 pending 題目（每筆約 10–17 秒）。此為觀察記錄，根因與處置由 Claude 判定。

## 回報

- 已依派工指示寫入本檔並回報 planner（回報 pane：wB:pE）。
- 測試員未修改任何程式、未寫入資料庫、未 commit/push。