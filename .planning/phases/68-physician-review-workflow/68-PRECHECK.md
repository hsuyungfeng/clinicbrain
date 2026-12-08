# Phase 68 Precheck (`68-PRECHECK.md`)

日期：2026-12-05  
執行者：agy（Plan Checker）  
模式：唯讀預檢（未寫入正式 `clinic.db`）

## 1. `.venv` pytest 可執行性

- `.venv/bin/pytest --version`：`pytest 9.2.0`（可正常執行）。

## 2. `scripts/review_faq.py --help` 輸出

- 狀態：正常（exit code 0）。
- 子命令：`{list,show,approve,reject,reset,mark-regen,pending-summary}`。
- 全域旗標：`--db DB`、`--allow-prod-db`（預設 `False`）。

## 3. `faq_review.py` 函式與 `review_faq` 呼叫點

- `src/pageindex/faq_review.py`：
  - `list_faqs`：L71
  - `set_review_status`：L315
- `grep -rn --exclude-dir=__pycache__ "review_faq" scripts tests | grep -E "approve|reject" | wc -l`：**4 處**。

## 4. 正式 `clinic.db`（唯讀 `mode=ro`）檢查

- `faq_review_log in prod clinic.db`：**`False`**（尚未建立，無表名衝突）。

## 回報

已寫入 `68-PRECHECK.md` 並將回報 Claude（pane `wB:p1`）。
