# Phase 64 夜間漏斗報表掛勾摘要（`64-nightly-funnel-hook-SUMMARY.md`）

日期：2026-12-04  
執行者：agy（Executor）  
Commit：`5ca9a4e`（`feat(nightly): run funnel report at end of nightly batch`）

## 1. 逐條對照驗收項目

1. **於 `scripts/run_nightly_batch.py` 的 `main()` 最末段呼叫漏斗報表**：
   - 採用行程內直接呼叫 `scripts.report_pipeline_funnel.generate_funnel_report()`（理由：避免子行程啟動開銷、可直接共用 `log_dir` 與當日日期，且方便單元測試以 `monkeypatch` 隔離）。
   - **呼叫位置（grep 證據）**：`scripts/run_nightly_batch.py` `L381`（`from scripts.report_pipeline_funnel import generate_funnel_report`）、`L383`（`generate_funnel_report(...)`）。
   - 未修改 `src/batch/prefect_flows.py`。
2. **失敗或告警不影響夜間批次結束碼**：
   - 以 `try...except` 包住報表呼叫；告警時記錄 `logger.warning("funnel_alert", stages=funnel_alerts)`，例外時記錄 `logger.warning("funnel_report_failed", error_type=type(exc).__name__)`，批次結束碼維持原本回傳值。
3. **硬性限制檢查**：
   - `prefect.yaml` 未修改、`--with-web-discovery` 預設維持 `False`、正式 `clinic.db` sha256：`b0559adff71ab60aafaa0b61ad2771db81be33b88d05b46f87ea383d07f96af6`（未變動）。
4. **單元測試（`tests/test_nightly_funnel_hook.py`）**：
   - `test_main_exit_code_unchanged_when_funnel_raises`：報表拋例外時 `main()` 仍回傳 `0`。
   - `test_main_exit_code_unchanged_when_funnel_alerts`：報表回傳連續零值告警時 `main()` 仍回傳 `0`。
5. **驗證輸出**：
   - `.venv/bin/python -m pytest tests/test_nightly_funnel_hook.py tests/test_funnel_report.py -q`：`3 passed in 1.61s`。
   - 隔離複本 `run_nightly_batch.py --db scratch/p64_replica/clinic.db --dry-run --log-dir scratch/p64_replica/logs`：正常結束（exit 0），記錄 `WARNING funnel_alert {"stages": ["faq_generated", "videos_rendered"]}`，並產出 `logs/funnel/2026-12-04.json`。

## 2. 回報

已寫入 `64-nightly-funnel-hook-SUMMARY.md` 並透過 herdr 回報 Claude（pane `wB:p1`）。
