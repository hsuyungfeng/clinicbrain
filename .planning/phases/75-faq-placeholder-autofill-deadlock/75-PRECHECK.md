# Phase 75 PRECHECK

日期：2026-12-17
工作目錄：`/home/hsuyungfeng/DevSoft/clinicbrain`（branch `main`）

## 1. Claude 查證事實核實（唯讀）

- **(a) 佔位文字與篩選行為**：**屬實**
  - `len(_DEFAULT_PLACEHOLDER_ANSWER)`：`52`
  - `THIN_ANSWER_CHARS`：`30`
  - `is_answer_thin("腦中風是什麼？", _DEFAULT_PLACEHOLDER_ANSWER)`：`False`
  - 唯讀查詢 `file:/home/hsuyungfeng/DevSoft/clinicbrain/clinic.db?mode=ro`：`get_pending_unanswered_ids(conn, limit=500)` 回傳 `0` 筆
- **(b) `enable_autofill_answers` 與階段位置**：**屬實**
  - `src/batch/runner.py:68`：`enable_autofill_answers: bool = True`
  - `src/batch/runner.py:801`：`BatchStage("autofill_answers", _stage_autofill_answers)`（`_BATCH_STAGES` 第 10 項，定義於 `runner.py:580`）
- **(c) `is_answer_thin` 的所有 import 點清單（共 10 處，含 8 處 `admin` 路由、1 處 `batch_answer_job`、1 處自身定義）**：
  1. `src/api/routes/admin/ask.py:20`
  2. `src/api/routes/admin/clinics.py:20`
  3. `src/api/routes/admin/faq_review.py:20`（`:112` 呼叫 `is_answer_thin` 設定 `needs_answer`）
  4. `src/api/routes/admin/shared.py:28`
  5. `src/api/routes/admin/trees.py:20`
  6. `src/api/routes/admin/upload.py:20`
  7. `src/api/routes/admin/videos.py:20`
  8. `src/api/routes/admin/visuals.py:20`
  9. `src/pageindex/batch_answer_job.py:18`（`:57` 呼叫 `is_answer_thin`）
  10. `src/pageindex/answer_generator.py:79`（定義處，`:225` 呼叫作為覆蓋保護）
- **循環 import 測試**：`import src.pageindex.answer_generator; import src.batch.gap_checker` 正常通過，無循環 import。

## 2. 全套 `tests/` 既有失敗基準（修正前）

指令：
```bash
REVIEW_PHYSICIAN=測試醫師 .venv/bin/python -m pytest tests/ -q -p no:cacheprovider --continue-on-collection-errors
```

結果：`41 failed, 2269 passed, 46 skipped, 15 warnings, 3 errors in 282.88s (0:04:42)`
（含 `test_patient_prefill_batch.py` 4 項、`test_patient_prefill_e2e.py` 6 項、`test_patient_prefill_special_e2e.py` 3 errors、`test_phase12_acceptance.py` 5 項、`test_phase22_e2e_acceptance.py` 1 項、`test_real_llm_batch.py` 1 項、`test_review_faq_cli.py` 1 項、`test_visual_assets_deep_audit.py` 1 項、`test_visual_assets_real_ir.py` 1 項、`test_visual_video_queue.py` 1 項，以及 `test_batch*.py`/`test_gap*.py`/`test_faq*.py` 等既有失敗。）
