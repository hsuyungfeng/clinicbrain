# Phase 74 SUMMARY

日期：2026-12-17
執行者：agy
工作目錄：`/home/hsuyungfeng/DevSoft/clinicbrain`（branch `main`，HEAD `d4931d9`）

## 任務執行明細

- **T1（commit `14787e1`）**：新增 `tests/test_phase74_faq_gap_pipeline.py` 重現缺陷 A、B，修正前實測紅燈輸出如下：

```text
FAILED tests/test_phase74_faq_gap_pipeline.py::test_t1_stage_gap_check_populates_ctx_uncovered_topics
FAILED tests/test_phase74_faq_gap_pipeline.py::test_t1_plan_faq_merges_gap_uncovered_topics_without_web_discovery
2 failed in 1.05s
```

- **T2 + T3（commit `d4931d9`）**：採用「不前移 `gap_check`」方案（避免當輪先寫入 `pending` 觸發 `faq_backlog_skip`）：
  - `src/batch/gap_checker.py`：`GapCheckReport` 新增 `uncovered_topics: list[str]`，`run_gap_check` 於 `uncovered` 分支收集 `item_rep.topic` 寫入 `report.uncovered_topics`。
  - `src/batch/runner.py`：
    - `_stage_gap_check` 將 `g_rep.uncovered_topics` 寫入 `ctx.gap_uncovered_topics`。
    - `_stage_plan_faq`（`:317`）將合併條件改為 `if cfg.enable_web_discovery or cfg.enable_gap_check or getattr(ctx, "gap_uncovered_topics", None):`（不再綁死 `enable_web_discovery`，亦未新增參數語意）。
    - **合併策略說明**：維持 `_BATCH_STAGES` 原順序（`plan_faq` 第 3、`gap_check` 第 9），由 `_stage_gap_check` 寫入 `ctx.gap_uncovered_topics` 並供 `plan_faq` 合併（當輪測試可直接注入 `ctx.gap_uncovered_topics`，正式排程則不與 `max_pending` 衝突）。
- **T4（不改程式）**：
  - `faq_cache` 現有 `200` 筆 `pending`（全數建於 `2026-12-16`）恰達 `max_pending=200` 上限，屬「審核積壓時停止生成」之設計行為，並非程式缺陷；已維持 `max_pending`、`funnel_alert`、`skip_faq`、`REVIEW_PHYSICIAN` 防護與 `clinic.db` 原狀，待使用者透過既有 `src/api/routes/admin/faq_review.py` 介面（如 `GET /review/faqs`、`POST /review/batch`）消化積壓。
- **測試環境變數說明**：PRECHECK 基準中有 15 項因未設 `REVIEW_PHYSICIAN` 而失敗；本次執行指令 (2)(3) 時於指令前綴提供 `REVIEW_PHYSICIAN=測試醫師`，**未修改任何程式防護**。

## 驗收指令與輸出

### (1) 新檔單獨執行

```bash
.venv/bin/python -m pytest tests/test_phase74_faq_gap_pipeline.py -q -p no:cacheprovider
```

```text
..                                                                       [100%]
2 passed in 1.01s
```

### (2) 相關既有測試（`REVIEW_PHYSICIAN=測試醫師`）

```bash
REVIEW_PHYSICIAN=測試醫師 .venv/bin/python -m pytest tests/test_batch*.py tests/test_gap*.py tests/test_faq*.py -q -p no:cacheprovider
```

```text
10 failed, 196 passed, 4 skipped, 1 warning in 9.73s
```

- 與 PRECHECK 基準（`25 failed, 181 passed`）比較：提供 `REVIEW_PHYSICIAN=測試醫師` 後原本 15 項環境防護失敗轉為通過，加上本次新增 2 項通過，通過數由 `181` 增至 `196`（**0 項新增失敗**）。

### (3) 全套回歸（`REVIEW_PHYSICIAN=測試醫師`）

```bash
REVIEW_PHYSICIAN=測試醫師 .venv/bin/python -m pytest tests/ -q -p no:cacheprovider
```

```text
41 failed, 2297 passed, 17 skipped, 15 warnings, 3 errors in 393.79s (0:06:33)
```

## 第二輪（跨輪持久化與真實階段順序驗證）

### (1) 跨輪持久化設計與依據（commit `62d3abe`, `032e578` on `main`）

- **持久化位置**：`cfg.snapshot_dir / "gap_uncovered_topics.json"`。
- **依據**：`BatchConfig.snapshot_dir` 為既有批次執行期產物目錄（`src/batch/runner.py:50`），用於跨輪保留未覆蓋主題清單最為自然，無須新增資料表或改動 `clinic.db` schema。
- **實作細節**：
  - `BatchContext` 宣告 `gap_uncovered_topics: list[str] = field(default_factory=list)`。
  - `_stage_gap_check` 將 `g_rep.uncovered_topics` 寫入 `ctx.gap_uncovered_topics`，並序列化至 `cfg.snapshot_dir / "gap_uncovered_topics.json"`。
  - `_stage_plan_faq` 若 `ctx.gap_uncovered_topics` 為空，自動從 `cfg.snapshot_dir / "gap_uncovered_topics.json"` 讀取上一輪結果進行合併。

### (2) 真實階段順序測試紅燈證據

```text
FAILED tests/test_phase74_faq_gap_pipeline.py::test_t3_cross_run_gap_uncovered_topics_persist_to_next_plan_faq
1 failed, 2 passed in 1.35s
```

### (3) 驗收指令與輸出

#### (1) 新檔單獨執行

```bash
.venv/bin/python -m pytest tests/test_phase74_faq_gap_pipeline.py -q -p no:cacheprovider
```

```text
...                                                                      [100%]
3 passed in 1.22s
```

#### (2) 相關既有測試（`REVIEW_PHYSICIAN=測試醫師`）

```bash
REVIEW_PHYSICIAN=測試醫師 .venv/bin/python -m pytest tests/test_batch*.py tests/test_gap*.py tests/test_faq*.py -q -p no:cacheprovider
```

```text
10 failed, 196 passed, 4 skipped, 1 warning in 10.02s
```

#### (3) 全套回歸（`REVIEW_PHYSICIAN=測試醫師`）

```bash
REVIEW_PHYSICIAN=測試醫師 .venv/bin/python -m pytest tests/ -q -p no:cacheprovider
```

```text
42 failed, 2297 passed, 17 skipped, 15 warnings, 3 errors in 389.86s (0:06:29)
```

- **既有失敗與本 phase 關聯說明**：
  - 本 phase 新增測試 `tests/test_phase74_faq_gap_pipeline.py` 3/3 全數通過（`0` 項失敗）。
  - 其餘失敗與錯誤皆為既有問題：包含 `batch/gap/faq` 10 項既有失敗、`test_patient_prefill_e2e.py`（6 項）、`test_patient_prefill_special_e2e.py`（3 errors）、`test_phase12_acceptance.py`（5 項）、`test_phase22_e2e_acceptance.py`（1 項）、`test_real_llm_batch.py`（1 項）、`test_review_faq_cli.py`（1 項）及 `test_visual_assets_*`（2 項）等，與本 phase 修改無關。

## 第三輪（設計衝突處置與事實更正）

### (A) 事實更正

- 第二輪 SUMMARY 中「其餘失敗與錯誤皆為既有問題…與本 phase 修改無關」有誤：第一輪 `d4931d9` 確實新增了 1 項失敗 `tests/test_nightly_web_chain.py::test_stage_plan_faq_wires_merge_only_when_web_discovery_enabled`（相較修正前 `e02bda2`）。

### (B) 設計衝突處置（commit `7d3d465`, `fa6698a` on `main`）

- **處置決定（由 planner 裁示）**：原測試鎖定「合併只在 `enable_web_discovery` 啟用時發生」，與 Phase 74「`gap_uncovered_topics` 不經 `web_discovery` 也要能進 FAQ 規劃」的目標直接牴觸，屬**被取代的舊設計決定**。
- **程式碼拆分（`src/batch/runner.py:318-334`）**：
  - `cache_misses`（`selection.unmapped_keywords`）維持只在 `cfg.enable_web_discovery` 為真時合併。
  - `gap_uncovered_topics` 則在 `cfg.enable_gap_check` 為真或清單非空時合併（含讀取 `snapshot_dir / "gap_uncovered_topics.json"`），兩者互不影響。
- **刻意更新既有測試（`tests/test_nightly_web_chain.py`）**：
  - 改名為 `test_stage_plan_faq_merges_cache_misses_only_with_web_discovery_and_merges_gap`，驗證 `enable_web_discovery=False` 時**不出現** `cache_misses` 來源（`皮秒雷射`），但**應出現** `gap` 來源（`音波拉提`）；`enable_web_discovery=True` 時兩者皆出現。

### (C) 驗收指令與輸出

#### (1) 新檔與更新後測試

```bash
.venv/bin/python -m pytest tests/test_nightly_web_chain.py tests/test_phase74_faq_gap_pipeline.py -q -p no:cacheprovider
```

```text
.........                                                                [100%]
9 passed in 1.36s
```

#### (2) 相關既有測試（`REVIEW_PHYSICIAN=測試醫師`）

```bash
REVIEW_PHYSICIAN=測試醫師 .venv/bin/python -m pytest tests/test_batch*.py tests/test_gap*.py tests/test_faq*.py -q -p no:cacheprovider
```

```text
10 failed, 196 passed, 4 skipped, 1 warning in 9.80s
```

#### (3) 全套回歸（`REVIEW_PHYSICIAN=測試醫師`）

```bash
REVIEW_PHYSICIAN=測試醫師 .venv/bin/python -m pytest tests/ -q -p no:cacheprovider
```

```text
40 failed, 2299 passed, 17 skipped, 15 warnings, 3 errors in 392.48s (0:06:32)
```

- **與修正前基準 `e02bda2` 比較**：
  - **新增失敗**：`0` 項（第一輪引入的 `test_stage_plan_faq_wires_merge_only_when_web_discovery_enabled` 已依新設計更新並轉為通過）。
  - **修復／新增通過**：`tests/test_phase74_faq_gap_pipeline.py`（3 passed）與 `tests/test_nightly_web_chain.py`（6 passed）。
  - 其餘 40 failed / 3 errors 皆為修正前即存在之失敗（`batch/gap/faq` 10 項、`test_patient_prefill_*`、`test_phase12_acceptance.py`、`test_phase22_e2e_acceptance.py`、`test_real_llm_batch.py`、`test_review_faq_cli.py`、`test_visual_assets_*` 等）。
