# Phase 74 PLANCHECK

日期：2026-12-17
審查對象：`.planning/phases/74-faq-pipeline-stage-order/74-PLAN.md`（repo `/home/hsuyungfeng/DevSoft/clinicbrain`，branch `main`）
結論：**PASS**（依以下 Q1–Q3 答案定稿後即可執行 T1–T4）

## 阻斷項（B#）

- 無（0 項）。

## 討論項（D#）

- **D1**：`74-PLAN.md` 第 1 節列出 Q1–Q3 待確認問題，答案如下，回寫計畫後即可執行。

## Q1–Q3 明確回答（附程式碼與資料依據）

### Q1：`gap_check` 移到 `plan_faq` 之前是否安全？階段相依與安全配套

- **結論**：**直接前移不安全**。若把 `gap_check` 移到 `plan_faq` 之前，`gap_check` 會先寫入 `pending` 撞到 `max_pending=200`，隨即觸發 `_stage_plan_faq`（`src/batch/runner.py:268-269`）的 `faq_backlog_skip`，反而讓 FAQ 規劃整段跳過。
- **階段相依依據**：
  - `src/batch/runner.py:768-782`（`_BATCH_STAGES`）：`plan_faq` 在第 3 位、`generate_faq` 在第 7 位、`gap_check` 在第 9 位。
  - `_stage_generate_faq` 依賴 `_stage_plan_faq` 產出的規劃主題；`_stage_gap_check`（`runner.py:724-758`）僅依賴 `ctx.conn` 與 `cfg`，不依賴 `plan_faq` 或 `generate_faq` 的產物。
- **安全順序與配套**：建議**維持 `gap_check` 在 `plan_faq` 之後**（不前移），由 `_stage_gap_check` 將未覆蓋主題寫入 `ctx.gap_uncovered_topics`（供當輪檢查／測試），並讓 `plan_faq` 合併來自 `ctx.gap_uncovered_topics`（或上一輪 gap 結果）的主題；如此不會在當輪先塞滿 `pending` 而觸發 `faq_backlog_skip`。

### Q2：`ctx.gap_uncovered_topics` 的寫入者、形狀與合併分支控制

- **寫入者與形狀**：由 `_stage_gap_check`（`src/batch/runner.py:738-754`）寫入 `ctx.gap_uncovered_topics`（`list[str]` 或主題物件清單）。目前 `run_gap_check`（`src/batch/gap_checker.py:643`）回傳的 `g_rep` 只把計數寫入 `summary.gap_uncovered`（`runner.py:752`），並未回傳主題清單，需由 `run_gap_check` 一併回傳 `uncovered_topics` 並寫入 `ctx.gap_uncovered_topics`。
- **合併分支控制**：`runner.py:317` 目前綁在 `if cfg.enable_web_discovery:`，應改為只要 `cfg.enable_gap_check`（或 `ctx.gap_uncovered_topics` 非空）即合併，無須發明新參數。

### Q3：`max_pending` 設計用意與既有審核路徑

- **(a) 是否為設計**：**是設計行為，非程式缺陷**。`src/batch/runner.py:66, 268-269` 的 `max_pending = 200` 用意即為「待審積壓達上限時停止生成」，真正阻塞是 `faq_cache` 現有 `200` 筆 `pending`（全數建於 `2026-12-16`）待醫師審核未消化。
- **(b) 既有審核介面／批次審核路徑**：`src/api/routes/admin/faq_review.py` 已提供完整審核端點：
  - `GET /review/faqs`（`:43`）檢索待審列表
  - `POST /review/faqs/{faq_id}/approve`（`:123`）與 `POST /review/faqs/{faq_id}/reject`（`:155`）單筆審核
  - `POST /review/batch`（`:274`）批量核准／駁回待審草稿
  - `GET /review/summary`（`:180`）審核儀表板摘要
