# 64-SUMMARY：來源擴充與每日抓取排程

> 執行者：agy（Executor）｜日期：2026-12-01｜狀態：T1–T5 完成

## 變更摘要

1. **T1（白名單審核狀態檢查）**：
   - 於 [source_allowlist.json](file:///home/hsuyungfeng/DevSoft/clinicbrain/data/icd10/source_allowlist.json) 為既有 3 個來源加入 `"review_status": "approved"` 與 `"reviewed_at": "2026-12-01"`；依 D3 於 `health99.hpa.gov.tw` 註記 `"review_note": "待收窄：path_prefixes 過寬"`（未自行收窄）。
   - 於 [policy.py](file:///home/hsuyungfeng/DevSoft/clinicbrain/src/scraper/policy.py) 的 `load_allowlist` 與 `check_url_allowed` 加入 `review_status == "approved"` 檢查，非 `approved` 一律拋出 `PolicyError(reason="not_approved")`。
2. **T2–T4（每日配額、背壓與 dry-run 入口）**：
   - 新增 [daily_fetch.py](file:///home/hsuyungfeng/DevSoft/clinicbrain/src/visual/daily_fetch.py)，設定 `DAILY_FETCH_CAP = 30`、`BACKPRESSURE_THRESHOLD = 30`。
   - 依 D1 實作 `count_pending_candidates`：僅統計 `status == "candidate"` 的 JSON 檔（排除 `NO_STATUS`）。
   - 實作 `compute_daily_fetch_quota` 與 `run_daily_fetch`（預設 `dry_run=True`，不發出任何網路請求），未修改任何排程設定。
3. **T5（單元測試）**：
   - 新增 [test_daily_fetch.py](file:///home/hsuyungfeng/DevSoft/clinicbrain/tests/test_daily_fetch.py)，覆蓋非 `approved` 拒絕、`DAILY_FETCH_CAP`、背壓邊界（29／30／31）與 `dry_run` 零網路呼叫。

## 驗收條件對照（A1–A7）

| ID | 狀態 | 證據 |
|----|------|------|
| A1 | PASS | `test_allowlist_rejects_non_approved` 驗證 `pending`/`rejected` 拋出 `PolicyError(reason="not_approved")` |
| A2 | PASS | `test_daily_fetch_cap_default` 驗證 `DAILY_FETCH_CAP == 30` |
| A3 | PASS | `test_backpressure_boundaries` 驗證 29→30、30→0、31→0，且 `NO_STATUS` 不計入 |
| A4 | PASS | `test_dry_run_makes_zero_network_calls` 驗證 `mock_fetch.call_count == 0` |
| A5 | PASS | 未觸碰 `golden/`、manifest、`clinic.db`、`rag.db` |
| A6 | PASS | 未修改任何 cron、scheduler、Prefect 排程 |
| A7 | PASS | `pytest tests/test_daily_fetch.py -v` **4 passed in 1.56s**；`py_compile` 通過 |

## 驗證輸出與 `git diff --stat`

```text
4 passed in 1.56s
PY_COMPILE_OK
 data/icd10/source_allowlist.json | 13 ++++++++++---
 src/scraper/policy.py            | 10 ++++++++++
 2 files changed, 20 insertions(+), 3 deletions(-)
```
（另新增 `src/visual/daily_fetch.py`、`tests/test_daily_fetch.py`。）

## 後續事項

- **D3**：`health99.hpa.gov.tw` 目前 `path_prefixes` 為 `["/"]`，待取得實際衛教路徑清單後應收窄。
