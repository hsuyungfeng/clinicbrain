# Phase 74 PLAN：FAQ 管線零產出（階段順序錯置、合併來源為死碼、待審佇列滿額）

日期：2026-12-17　規劃：Claude　審查／預檢／執行：agy　驗收：Claude　狀態：PLANCHECK PASS，可執行

## 0. 背景（已查證，2026-12-17 Claude 實測）

夜間批次 `clinicbrain-nightly-batch`（每日 03:30）今日執行 57 分鐘、狀態 COMPLETED，但：

```text
batch_summary {"faq_topics_planned": 0, "faq_topics_processed": 0, "faq_inserted": 0, ...}
funnel_alert {"stages": ["faq_generated"]}
```

動畫渲染正常（`videos_rendered: 30`，Phase 72 改版後首次重算），FAQ 則連續多日零產出
（`grep '"faq_inserted": [0-9]*' logs/nightly_batch/*.log` 回溯至 2026-12-02 皆為 0）。

### 缺陷 A：`gap_check` 排在 `plan_faq` 之後，當天找到的題目餵不進 FAQ 規劃

- `src/batch/runner.py:768` `_BATCH_STAGES` 順序為
  `soap → web_discovery → plan_faq(3) → plan_trees → dry_run_check → health_check → generate_faq(7) → rebuild_trees → gap_check(9) → …`
- 今日時間戳佐證：`topic_selection_info` 03:30:01（FAQ 規劃）早於
  `gap_check_stage_completed` 03:30:03（找到 `uncovered: 61`）。
- 後果：gap 檢查每天找出的未覆蓋主題，最快也要**隔天**才可能進入 FAQ 規劃。

### 缺陷 B：合併 gap 來源的程式碼是死碼（兩重失效）

- `runner.py:317` 的合併分支條件為 `if cfg.enable_web_discovery:`，
  而 `enable_web_discovery` 預設 `False`（`runner.py:85`），僅由 CLI `--with-web-discovery` 開啟
  （`scripts/run_nightly_batch.py:265,394`）。
- `prefect.yaml` 的 `clinicbrain-nightly-batch` 參數**沒有**這一項，
  `src/batch/prefect_flows.py` 也未傳遞 → 排程路徑永遠為 `False`。
- 即使開啟亦無效：`runner.py:322` 讀取 `getattr(ctx, "gap_uncovered_topics", [])`，
  但**全專案沒有任何地方寫入 `ctx.gap_uncovered_topics`**（`grep -rn gap_uncovered_topics src/` 僅此一處讀取）。
  `_stage_gap_check` 只把結果寫進 `summary.gap_uncovered`（計數），未保留主題清單。

### 缺陷 C：待審佇列已達上限，下次起 FAQ 規劃會被整段跳過

- `_stage_plan_faq`（`runner.py:270-274`）：`pending_count >= cfg.max_pending` 時記 `faq_backlog_skip` 並直接 return。
- DB 現況（唯讀查證）：`faq_cache` 的 `review_status` 分布為 `approved 1493 / pending 200 / rejected 145`，
  **pending 恰為 200 = `max_pending`**。200 筆全部建立於 2026-12-16，由 gap_check 寫入（例：`icd10-dental-k05-30` 牙周病系列）。
- 今日 03:30:01 規劃時尚未撞上限才得以執行；但目前已滿額，**下次執行會直接觸發 `faq_backlog_skip`**。
- 注意：`prefill_pending_cap_reached` 是 **prefill 階段**（病人衛教預生成）的獨立上限，與本缺陷不同，勿混為一談。

### 其他觀察（非缺陷，供背景）

- 2026-12-16 的夜間批次參數為 `"skip_faq": true`，當日 FAQ 被整段關閉；12-17 已回到 `false`。
  何時、為何被改尚未查明，不在本 phase 範圍。
- `general_skipped_count: 49` 表示種子來源的候選問題在 FAQ 庫中皆已存在，種子清單已耗盡。

## 1. 待確認問題（PLANCHECK 必須回答，答案回寫後才可執行）

- **Q1**：缺陷 A 的修法。把 `gap_check` 移到 `plan_faq` 之前是否安全？
  移動後 gap 會先寫入 200 筆 pending，隨即觸發缺陷 C 的 `faq_backlog_skip`，使 FAQ 規劃反而整段跳過——
  **順序一改就必須同時處理 C，否則情況更糟**。請確認階段間的其他相依（`ctx` 欄位、`summary` 欄位、
  `_stage_generate_faq` 是否依賴 `plan_faq` 的產物），並提出安全的順序與配套。
- **Q2**：缺陷 B 的修法。`ctx.gap_uncovered_topics` 應由誰寫入、資料形狀為何
  （`run_gap_check` 的回傳 `g_rep` 是否已含主題清單而非僅計數）？
  合併分支是否應改以獨立開關（而非 `enable_web_discovery`）控制？請依既有設計判斷，不要自行發明新參數語意。
- **Q3**：缺陷 C 的處置。200 筆 pending 是**待醫師審核**的內容，不得由代理自行核准或刪除。
  請確認：(a) `max_pending` 的用意是否就是「審核積壓時停止生成」（若是，則 C 不是缺陷而是設計，
  真正的阻塞是審核未進行，需使用者處理）；(b) 是否有既有的審核介面或批次審核路徑可供使用者消化這 200 筆。

## 1.1 已確認答案（agy PLANCHECK，Claude 核實後回寫）

- **Q1 → 不前移 `gap_check`**。直接前移會先塞滿 `pending` 而觸發 `faq_backlog_skip`，使 FAQ 規劃整段跳過，情況更糟。
  改為：維持階段順序，由 `_stage_gap_check` 把未覆蓋主題寫入 `ctx.gap_uncovered_topics`，
  並讓 `_stage_plan_faq` 合併該清單（當輪或上一輪結果）。
  相依確認：`_stage_generate_faq` 依賴 `plan_faq` 的產物；`_stage_gap_check` 只依賴 `ctx.conn` 與 `cfg`，不依賴前兩者。
- **Q2**：`run_gap_check`（`src/batch/gap_checker.py:643`）目前只回傳計數，需一併回傳未覆蓋主題清單，
  由 `_stage_gap_check`（`runner.py:738-754`）寫入 `ctx.gap_uncovered_topics`。
  合併分支（`runner.py:317`）改綁 `cfg.enable_gap_check`（或 `ctx.gap_uncovered_topics` 非空），不新增參數語意。
- **Q3 → `max_pending` 是設計行為，非缺陷**。真正阻塞是 `faq_cache` 的 200 筆 pending 待醫師審核未消化。
  既有審核路徑：`src/api/routes/admin/faq_review.py` 的 `GET /review/faqs`、
  `POST /review/faqs/{faq_id}/approve`、`/reject`、`POST /review/batch`、`GET /review/summary`。
  **因此 T4 不改程式**，改由 Claude 回報使用者處理審核積壓。

**Claude 補充核實（2026-12-17）**

- `REVIEW_PHYSICIAN` **已正確設定於實際服務**：clinicbrain API 由使用者層 systemd 管理
  （`~/.config/systemd/user/clinicbrain-api.service`，PID 2752，`127.0.0.1:8002`，`enabled` 且 `Linger=yes`）。
  `faq_review_log` 有 15 筆紀錄、審核者「徐醫師」，最近一批為 2026-12-16 02:27。審核管道暢通。
- PRECHECK 記錄的 25 項既有失敗，經 Claude 抽查為**測試環境未設 `REVIEW_PHYSICIAN`** 所致
  （`RuntimeError: REVIEW_PHYSICIAN 未設定，拒絕執行審核狀態變更`），非功能損壞。
  執行與驗收時若要跑這些測試，須自行在測試環境提供該變數；**不得**為此修改 `faq_review.py` 的防護。

## 2. 任務（待 Q1–Q3 回答後定稿，先寫測試再修）

### T1 重現測試（先行，必須先紅）

- 以臨時 DB 建構「gap 找到未覆蓋主題」的情境，斷言目前這些主題不會出現在 FAQ 規劃候選中。
- 斷言 `ctx.gap_uncovered_topics` 目前恆為空。
- 修正前必須先失敗，agy 須在 SUMMARY 貼出紅燈輸出。

### T2 修正缺陷 B（死碼）

- 讓 `_stage_gap_check` 保留未覆蓋主題清單到 ctx，並讓合併分支實際可用。

### T3 修正缺陷 A（順序）

- 依 Q1 結論調整階段順序或改以「上一輪 gap 結果」餵入，確保不與缺陷 C 互相惡化。

### T4 缺陷 C 的處置

- 依 Q3 結論：若為設計行為則**不改程式**，改為在 SUMMARY 說明並由 Claude 回報使用者處理審核積壓。

## 3. 測試與驗收

- 新測試：`.venv/bin/python -m pytest tests/<新檔> -q -p no:cacheprovider`
- 相關既有測試：`.venv/bin/python -m pytest tests/ -q -p no:cacheprovider -k "batch or runner or gap or faq"`
- 回歸：`.venv/bin/python -m pytest tests/ -q -p no:cacheprovider`
  （既有失敗須與 PRECHECK 基準逐項比較，不得混充）
- 驗收由 Claude 重跑並產出 `74-UAT.md`。

## 4. 執行限制

- **不得寫入正式 `clinic.db`**：一律使用臨時 DB 或副本。
- **不得核准、刪除或修改任何 `faq_cache` 的 pending 列**——那是待醫師審核的醫療內容。
- 不得為了讓 `funnel_alert` 消失而放寬 `max_pending` 或關閉警報。
- 不得改動 `skip_faq` 的排程參數（屬部署決定，由 Claude 與使用者處理）。
- 不得 push、不得 merge；每修一項就 commit。
- 真值與黃金集唯讀（CLAUDE.md §1）。

## 5. 不在範圍

- 2026-12-16 `skip_faq: true` 的來源調查。
- prefill 階段的 200 筆上限（不同佇列）。
- 05:00 `clinicbrain-video-render` 空轉（佇列為 0 列，屬設計：僅後台核准推理樹時入列）。
