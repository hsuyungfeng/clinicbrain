# Phase 75 UAT（Claude，2026-12-17 11:0x）

**對象**：`clinicbrain` branch `main`，HEAD `726dbd3`（未 push）。
**結論：PASS。** 自鎖已解除，全套回歸零新增失敗。但本 phase 的生效會帶來一項營運副作用，見第五節。

## 一、Claude 獨立驗證（非引用代理數據）

```bash
REVIEW_PHYSICIAN=測試醫師 .venv/bin/python -m pytest tests/ -q -p no:cacheprovider \
  --continue-on-collection-errors --ignore=tests/test_real_llm_batch.py
```

```text
37 failed, 2302 passed, 17 skipped, 3 errors in 422.58s (0:07:02)
```

與修正前基準（Phase 74 UAT 所取、同樣扣除 `test_real_llm_batch.py`）逐項比對：

| 項目 | 數量 |
|---|---|
| 基準失敗 | 44 |
| 本次失敗 | 40 |
| **新增失敗** | **0** |
| 減少失敗 | 4 |

減少的 4 項（`test_prefect_flows.py` 收集錯誤、`test_batch_runner.py::test_time_budget_exhaustion`、
`test_nightly_systemd_templates.py::test_nightly_service_template`、
`test_patient_prefill_e2e.py::test_7_offline_llm_status_llm_unavailable`）與佔位答案判斷無直接關聯，
**不歸功於本 phase**；較可能是基準取樣環境差異（基準在 symlink worktree 中執行）。原因未確認。

## 二、逐項核對

| 項目 | 結論 | 證據 |
|---|---|---|
| 常數位置與分層方向 | **PASS** | `GAP_PLACEHOLDER_ANSWER` 定義於 `src/pageindex/answer_generator.py`，由 `src/batch/gap_checker.py` 匯入；`pageindex` 未反向依賴 `batch` |
| 精確比對（非包含／模糊） | **PASS** | `if not a or a == GAP_PLACEHOLDER_ANSWER:`，其中 `a = (answer or "").strip()` |
| 未調整 `THIN_ANSWER_CHARS` | **PASS** | 仍為 30，未異動 |
| 覆蓋保護未被破壞 | **PASS** | 新測試 `test_t1_substantive_answer_not_marked_thin` 斷言 ≥30 字實質內容仍回 `False` |
| 既有 200 筆不需回填 | **PASS** | Claude 唯讀查證：200/200 筆 `answer` 完全等於該常數，長度分布僅 `[52]`；未改寫任何列 |
| 未動 `faq_cache` pending 列 | **PASS** | 查證後 `pending` 仍為 200、`仍是佔位 200`，資料未被代理改寫 |
| 三個消費端一致生效 | **PASS** | 三者皆呼叫同一 `is_answer_thin`：`batch_answer_job.py:57`（夜間 autofill）、`faq_review.py:112`（Web「待補齊」旗標）、`answer_generator.py:225`（覆蓋保護） |

## 三、Hermes（Tester）執行結果

首次依新流程由 Hermes 擔任測試員，產出 `75-TEST.md`。

| 指令 | 結果 |
|---|---|
| (1) 新測試檔 | 3 passed in 1.18s |
| (2) batch/gap/faq/answer | 9 failed, 232 passed, 4 skipped in 15.24s（9 項皆在既有清單） |
| (3) 全套回歸 | **TIMEOUT 未完成**（601.8s，67% 處），由 Claude 接手 |

Hermes 如實記錄逾時與卡住位置、未下驗收結論，符合測試員角色。

## 四、Claude 自身誤判的更正（重要）

Claude 最初將 (3) 的卡住歸因為「Hermes 佔用本地 `:8080`，與測試互等」，並把此說法寫入派工訊息。
**此判斷錯誤。** Hermes 在「測試員備註」中保留了實際觀察：

> `test_real_llm_tree_rebuild` 之 autofill 階段正以真實 LLM 逐筆處理 `faq_cache` 中 200 筆 pending 題目（每筆約 10–17 秒）

Claude 查證後確認 Hermes 正確：

- `tests/test_real_llm_batch.py` 的兩個測試使用**正式庫的隔離複本**（含那 200 筆佔位題）。
- 兩者皆呼叫 `run_batch`，其 `BatchConfig` 未關閉 `enable_autofill_answers`（預設 `True`）。
- **Phase 75 修正生效後**，autofill 首次挑中這 200 筆，開始真實生成：200 × 10–17s ≈ **33–57 分鐘**。
- 修正前該測試能快速失敗，正因 autofill 挑不到任何列。

**教訓**：要求代理「只記錄、不下結論」確實有價值——它保留了 planner 判斷錯誤時的更正依據。
派工訊息中夾帶 planner 的推測時，應明確標示為推測，避免誘導代理附和。

## 五、生效後的營運副作用（需處置）

同一邏輯會在夜間批次重演：

- `_stage_autofill_answers` 為第 10 階段，其上限為 `cfg.max_pending`（200）。
- 200 筆 × 10–17s ≈ 33–57 分鐘，而夜間批次 `time_budget_seconds` 為 **3600**（`prefect.yaml:48`）。
- 預算耗盡時該階段 `return True`，而 `runner.py:843` 的 `if stage.run(ctx): return ctx.summary` 會**讓整個 run_batch 提早結束**。
- autofill 之後還有 `patient_prefill`、`visual_autodraft`、**`video_render`**——這些可能整晚不執行。

**影響**：Phase 72 的 403 支影片重渲染（目前 `video_render_limit=30`）可能連續數晚停擺。

**已採取**：使用者於 2026-12-17 白天以審核頁「一鍵背景自動補齊」手動消化 200 筆，
使夜間批次只剩少量待補，預算留給影片渲染。

## 六、未涵蓋範圍

- **`tests/test_real_llm_batch.py` 的 2 個測試未執行**（`test_real_llm_faq_generation`、`test_real_llm_tree_rebuild`）。
  它們現在會真實生成 200 筆，單次約 1 小時。待 200 筆佔位消化後再跑才有意義。
- 既有 40 項失敗未處理（修正前即存在）。
- 本 phase 未 push。

## 七、流程發現（供後續派工參考）

1. **Hermes 的能力邊界**：凡會呼叫本地 `:8080` 的測試，Hermes 執行時與自身模型服務爭用，且耗時不可控；
   派工時應明確排除（`--ignore`）或改由 Claude 執行。
2. **Hermes 的角色邊界**：本次 Hermes 花約 28 分鐘自行除錯（查行程、docker、讀測試原始碼），超出測試員職責。
   測試員遇卡住只需記錄「指令、逾時秒數、卡在哪個測試」。已於派工中更正。
3. **環境陷阱**：此環境的 hook 會把 `grep` 改寫為 `rtk grep`，其輸出為「N matches in M files」摘要而非過濾後的行。
   **做檔案過濾比對時不可使用 `grep`**，應改用 Python 或 `sed`。Claude 本次曾因此算出 40 項假的新增失敗。
