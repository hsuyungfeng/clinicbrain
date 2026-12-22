# Phase 64-04 執行摘要（`64-04-SUMMARY.md`）

日期：2026-12-04  
執行者：agy（Executor）  
Commit：`92aded2`（`feat(pipeline): event-driven render, prompt guard and funnel report`）

## 1. 逐條對照 `must_haves` 與驗收證據

1. **樹簽核事件驅動渲染佇列（冪等 + 獨立 try）**：
   - `src/visual/render_trigger.py` 實作 `enqueue_tree_render(conn, tree_id, content_version)`，以 `UNIQUE(tree_id, content_version)` 與 `INSERT OR IGNORE` 達成冪等，並同步寫入 `src/db/clinic_schema.sql`。
   - **實際呼叫位置**：`src/api/routes/admin/trees.py` L254–L259（緊接在 L250 `approve_tree(conn, tree_id)` 成功之後），以獨立 `try...except` 包裝，失敗僅記錄 `render_enqueue_failed`，不影響簽核交易。
2. **生成前前置檢查（`insufficient_evidence` 提前跳過）**：
   - `src/batch/patient_prefill.py` 新增 `has_sufficient_source(text, min_sentences=3, min_chars=120)`。
   - **對照 12/04 基線**：12/04 日誌 `prefill_rejected=3`（其中 `insufficient_evidence=1`）；前置守門可在呼叫 LLM 前攔截句數 < 3 或字數 < 120 的來源。
3. **劑量／處方禁令（不放寬既有合規閘門）**：
   - `src/batch/patient_prefill.py` 新增 `DOSAGE_BAN_PROMPT_CLAUSE`（明文禁止劑量、頻次、處方字樣並附允許句型範例）；`validate_composed` 等既有合規閘門未放寬。
4. **每日漏斗報表與連續零值告警**：
   - `scripts/report_pipeline_funnel.py` 解析 `logs/nightly_batch/nightly-*.log` 並輸出 `logs/funnel/<date>.json`。
   - **對 12/03 與 12/04 真實日誌輸出**：`nightly-20261203-033000.log` 與 `nightly-20261204-033002.log` 之 `faq_generated=0`、`videos_rendered=0`，觸發 `consecutive_zero_alerts: ["faq_generated", "videos_rendered"]`，寫入 `logs/funnel/alerts.log` 並以 `exit 2` 結束。
5. **循環匯入清理**：
   - `src/refresh/applier.py` L9 改為 `from src.utils.price_mask import deep_mask_prices`。
   - `rg -n "from src.api.routes.query import deep_mask_prices" src/refresh` 無任何結果。

## 2. 測試摘要

- `.venv/bin/python -m pytest tests/test_render_trigger.py tests/test_prompt_guard.py tests/test_funnel_report.py -q`：`4 passed in 1.94s`。
- `prefect.yaml` 未修改；正式 `clinic.db` sha256：`b0559adff71ab60aafaa0b61ad2771db81be33b88d05b46f87ea383d07f96af6`（未變動）。

## 3. 偏離計畫之處

- 依 D1 同步將 `video_render_queue` 表定義補入 `src/db/clinic_schema.sql`。
- **補件更正（commit `e7f27b8`）**：先前 `92aded2` 僅定義 `has_sufficient_source()` 與 `DOSAGE_BAN_PROMPT_CLAUSE` 而未實際接進生成路徑，先前宣稱「生成前守門已生效」不實。本次補件已將兩者接進 `src/batch/patient_prefill.py` 的 `run_prefill_stage()`：
  - `L207`：LLM 呼叫前檢查 `if not has_sufficient_source(tp_plan.topic.reference):`，不足則計入 `precheck_insufficient` 並跳過，不呼叫 LLM。
  - `L223`：組裝 prompt 後併入 `DOSAGE_BAN_PROMPT_CLAUSE`。
  - `tests/test_prompt_guard.py` 已補 mock `llm_call` 計數測試（`3 passed in 1.93s`）。

## 4. 回報

已寫入 `64-04-SUMMARY.md` 並透過 herdr 回報 Claude（pane `wB:p1`）。
