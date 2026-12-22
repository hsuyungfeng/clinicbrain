# Phase 74 UAT（Claude，2026-12-17 09:3x）

**對象**：`clinicbrain` branch `main`，HEAD `fa6698a`（未 push）。
**結論：PASS（程式面）。** 三輪修正後零新增失敗，但 **FAQ 產出不會因本 phase 而恢復**，原因見第四節。

## 一、Claude 獨立驗證（隔離 worktree，非引用 agy 數據）

方法：於 `/tmp/.../scratchpad` 建立臨時 worktree，symlink 正式 `clinic.db` 與 `data/`（測試經 `conftest.py` 導向臨時路徑，不寫正式庫），
統一加 `--continue-on-collection-errors` 並前綴 `REVIEW_PHYSICIAN=測試醫師`，與修正前基準 `e02bda2` 比對。

| 版本 | 全套失敗數 | 相對基準新增 |
|---|---|---|
| `e02bda2`（修正前基準） | 45 | — |
| `d4931d9`（第一輪） | 46 | **+1**：`test_stage_plan_faq_wires_merge_only_when_web_discovery_enabled` |
| `032e578`（第二輪） | 46 | +1（同上，未解） |
| `fa6698a`（第三輪，HEAD） | **45** | **0** |

目標測試：`tests/test_nightly_web_chain.py` 與 `tests/test_phase74_faq_gap_pipeline.py` → `9 passed`。

## 二、逐項核對

| 項目 | 結論 | 證據 |
|---|---|---|
| 缺陷 B：`ctx.gap_uncovered_topics` 無人寫入（死碼） | **PASS** | `gap_checker.GapCheckReport` 新增 `uncovered_topics`，`_stage_gap_check` 寫入 ctx；`BatchContext` 已宣告該欄位 |
| 缺陷 A：`plan_faq`（第 3 階段）看不到 `gap_check`（第 9 階段）結果 | **PASS** | 改為跨輪持久化至 `cfg.snapshot_dir/gap_uncovered_topics.json`，`plan_faq` 於 ctx 為空時讀取上一輪結果 |
| 跨輪行為有真實驗證 | **PASS** | `test_t3_cross_run_gap_uncovered_topics_persist_to_next_plan_faq` 以**全新 BatchContext** 跑第二輪，非注入式斷言；第二輪前為紅燈 |
| 兩種來源解耦 | **PASS** | `cache_misses` 僅在 `enable_web_discovery` 合併；`gap_uncovered_topics` 於 `enable_gap_check` 合併，互不影響 |
| 未放寬 `max_pending`／未關閉 `funnel_alert` | **PASS** | 兩者未被修改 |
| 未改 `faq_review.py` 的 `REVIEW_PHYSICIAN` 防護 | **PASS** | 未異動；測試改以指令前綴提供變數 |
| 未動 `faq_cache` pending 列、未寫正式 DB | **PASS** | `faq_cache` 分布仍為 approved 1493／pending 200／rejected 145 |

## 三、刻意取代的舊設計決定（需留存）

既有測試 `test_stage_plan_faq_wires_merge_only_when_web_discovery_enabled` 鎖定
「`plan_faq` 的合併只在 `enable_web_discovery` 為真時發生」，其 ctx 已帶 `gap_uncovered_topics` 並斷言關閉時 `planned_topics == []`。
此決定與 Phase 74 目標（gap 主題不經 web discovery 也要能進 FAQ 規劃）直接牴觸。

**planner 裁示**：該決定被本 phase 取代。測試改名為
`test_stage_plan_faq_merges_cache_misses_only_with_web_discovery_and_merges_gap`，
斷言由「必須為空」改為兩條更精確的條件（`皮秒雷射` 不出現、`音波拉提` 出現）。
斷言未被刪除或弱化，且此變更由 Claude 指示、agy 執行、SUMMARY 明載，非靜默修改。

## 四、本 phase 不能解決的事（重要）

**FAQ 產出不會因本 phase 而恢復。** `faq_cache` 現有 200 筆 pending 恰達 `max_pending=200`，
`_stage_plan_faq` 依設計會直接 `faq_backlog_skip`。這是「審核積壓時停止生成」的刻意行為，不是缺陷。

- **2026-12-17 補查更正（Claude）**：這 200 筆**不是可供審核的衛教內容，而是空殼**。
  40 個主題 × 每主題 5 題，`source_type` 皆為 `llm_generated`，但 `answer` 全是同一句佔位文字：
  「此為系統依高頻診斷碼或近期醫療趨勢預先建立之待審衛教題目，請由本地模型自動補齊或醫師審核編修後再行發布。」
  主題分布為西醫 12、中醫 8、牙科 4、健保門診 16，皆為正規 ICD-10 基層常見診斷。
- **因此「請醫師消化積壓」的描述不準確**：目前沒有實質內容可審。真正的狀況是一個**自鎖**——
  gap 檢查負責開題目、後續步驟負責補答案，但補答案那一步未發生；空殼佔滿 `max_pending=200` 配額後，
  FAQ 生成被 `faq_backlog_skip` 卡死，而空殼本身也等不到答案。
- **待查（不在本 phase 範圍）**：佔位文字明言「請由本地模型自動補齊」，表示設計上應有自動補答案的步驟，
  該步驟為何未執行需另行調查。
- 既有審核路徑仍可用（`src/api/routes/admin/faq_review.py`，API 於 `127.0.0.1:8002`，`REVIEW_PHYSICIAN` 已設定），
  但須先有實質答案才有審核意義。

## 五、過程中的回報問題（留作後續派工參考）

1. 第一輪的修正**在正式排程中完全不生效**：`ctx.gap_uncovered_topics` 僅在第 9 階段寫入，而 `plan_faq` 是第 3 階段，
   `BatchContext` 當時未宣告該欄位。兩個單元測試之所以通過，是因為測試自行注入該欄位或直接呼叫 `_stage_gap_check`，未走真實順序。
2. 第二輪 SUMMARY 稱「其餘失敗皆為既有問題」，與隔離比對不符（實際新增 1 項）。第三輪已自行更正並載明。
3. 教訓：代理回報的「既有失敗」必須以**相同條件的隔離基準**複核；worktree 缺 `clinic.db`／`data/` 會在收集階段中斷，
   未加 `--continue-on-collection-errors` 時會產生假基準（Claude 本次亦一度因此誤判）。

## 六、未涵蓋範圍

- 既有 45 項失敗未處理（修正前即存在）。
- 2026-12-16 `skip_faq: true` 的來源未調查（計畫第 5 節已列為不在範圍）。
- 本 phase 未 push。
