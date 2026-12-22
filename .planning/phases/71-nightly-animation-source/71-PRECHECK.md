# Phase 71 PRECHECK（唯讀實測，2026-12-15）

**結論：PASS**

## 1. Python 與測試環境
- `.venv/bin/python -m pytest --version`：`pytest 9.2.0`
- 正式 `clinic.db`：未觸及、未寫入。

## 2. 入口與相依實測（唯讀）
- **`src/batch/prefect_flows.py`**：
  - `nightly_batch_task`（`:109`）與 `nightly_batch_flow`（`:248`）目前有 `time_budget_seconds: float = 3600.0`（`:116`、`:254`），尚無 `enable_visual_autodraft` 與 `max_visual_autodraft` 參數。
- **`prefect.yaml`**：
  - `clinicbrain-nightly-batch` 部署目前 `time_budget_seconds: 3600.0`（`:48`），尚無 `enable_visual_autodraft` 與 `max_visual_autodraft`。
- **`scripts/run_nightly_batch.py`**：
  - 已有 `--enable-visual-autodraft`（`:130`）與 `time_budget_seconds`（`:351`）。
- **`src/batch/runner.py`**：
  - `BatchStage` 清單（`:778-779`）已有 `BatchStage("visual_autodraft", _stage_visual_autodraft)` 與 `BatchStage("video_render", _stage_video_render)`。
- **`src/visual/autodraft.py`**：
  - `autodraft_tree_to_pending`（`:1366`）docstring 明定 `review_status` 恆為 `pending`、同一 `topic_key` 已存在則回傳 `{"status": "skipped", "code": "already_exists"}`。
  - `grep -n "medical_safety" src/visual/autodraft.py` 無直接命中（若需套用須確認 `_generate_candidate` 或另行補上）。
