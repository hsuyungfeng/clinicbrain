# 59-PLAN：萃取失敗記錄原因＋自動重試（降低 offline_fallback 率）

> 作者：Claude（Planner）｜日期：2026-11-29｜狀態：草案，待 agy PLANCHECK／PRECHECK
> 專案：`./clinicbrain`｜代理工作目錄：`cd /home/hsuyungfeng/DevSoft/clinicbrain`（絕對路徑）
> 前置：Phase 58（commit `65126b8`，branch `phase-58-firecrawl-icd10-grounding`）

## 0. 背景（Claude 已實測追查）
58 的 J45.909 退回 `offline_fallback`，根因已查明：
- `enrich_with_llm`（`src/visual/icd10_enrichment.py` 約 L644–663）以 `except Exception` **吞掉失敗原因**，只回 `(enrich_entry(entry), "offline_fallback")`，無法追溯為何退回。
- 實測 7 次 J45.909：**6 次通過、1 次 `forbidden_phrase`**（`management_care` 段出現禁詞「根治」）。屬 LLM 偶發輸出（失敗率 ~14%），非結構性 bug；fallback 是設計內 fail-safe。
- `validate_summary` 本就回傳具體 code（`summary_schema/summary_length/arabic_digit/forbidden_phrase/dosage_or_price`），只是被丟棄。

目標：(1) 把失敗原因**記錄下來可追溯**；(2) 失敗時**自動重試**，把真·原文接地率拉高（現 2/3）。

## 1. 硬約束（相容性，Claude 已盤點呼叫端）
`enrich_with_llm` 是共享介面，呼叫端：
- `src/visual/firecrawl_grounding.py:215`（58 管線）
- `scripts/enrich_icd10_primary_care.py:58`
- `tests/test_icd10_primary_care.py`（L278/290/293/297，依賴 `out, origin = enrich_with_llm(...)` 二元組）

→ **嚴禁改動 `(entry, source)` 二元組回傳簽章與既有預設行為**。新功能一律走「可選參數，預設維持現狀」。

## 2. 任務
- **T1 記錄失敗原因（不破壞簽章）**
  - `enrich_with_llm` 新增可選參數 `on_attempt_fail: Callable[[str], None] | None = None`；每次萃取失敗時以 `validate_summary` 的 code（或 `parse_error`／`llm_call_error`）呼叫它。
  - 同時以模組 logger `logger.warning` 記錄失敗 code（不含原文，符合既有「不洩漏原始輸出」原則）。
  - 既有呼叫端不傳此參數 → 行為完全不變。
- **T2 自動重試（不破壞簽章）**
  - `enrich_with_llm` 新增可選參數 `max_attempts: int = 1`（預設 1＝現行單次行為）。
  - 迴圈最多 `max_attempts` 次呼叫 `llm_call`＋`parse`＋`validate_summary`；任一次通過即用該結果；全部失敗才退 `enrich_entry` 離線種子庫（仍標 `offline_fallback`）。
  - **不改 prompt 內容為本任務預設**；但允許在 `firecrawl_grounding._build_grounded_prompt` 末加一句強化規則「嚴禁出現『根治／保證／百分之』等療效保證字樣，數字一律用中文」（只影響 58 管線，不動共享 prompt `build_llm_prompt`）。
- **T3 候選記錄 fallback_reason（58 管線）**
  - `src/visual/firecrawl_grounding.py::extract_and_validate_candidate`：以 `max_attempts=3` 呼叫 `enrich_with_llm`，並用 `on_attempt_fail` 收集最後一次失敗 code，寫入候選 payload 新欄位 `fallback_reason`（成功時為 `null`／不存在；fallback 時為 code）。
  - 同步在報告 `eval_grounding_quality.py` 區分「真·原文接地（llm）」與「offline_fallback」兩種計數，輸出「真·原文接地率」。
- **T4 測試**
  - `tests/`：(a) 既有 `enrich_with_llm` 二元組呼叫仍通過（回歸）；(b) `max_attempts=3` 下「前兩次失敗、第三次成功」會回 `llm`；(c) 全失敗回 `offline_fallback` 且 `on_attempt_fail` 收到正確 code；(d) 候選 `fallback_reason` 正確寫入；(e) 報告區分 llm vs fallback 計數。全 mock（不打網路／LLM／DB）。

## 3. 紅線（不做）
- 不改 `enrich_with_llm` 既有回傳簽章與預設行為；不破壞既有三個呼叫端與測試。
- 不碰 `golden/`、`blind/` 真值；不自動入庫、不自動算動畫、不排程。
- 不寫 `clinic.db`／`rag.db`；不 push、不重啟服務；不改 `doctor-toolbox-post/firecrawl/*`。
- 重試上限要有界（`max_attempts` 小，如 3），避免長時間佔用 8080 本地 LLM 鎖。

## 4. 驗收條件
1. `.venv/bin/pytest tests/test_icd10_primary_care.py tests/test_firecrawl_grounding.py` 加新測試全通過；既有測試不退步。
2. 回歸測試證明「不傳新參數時行為與現狀一致」（二元組、`max_attempts` 預設 1）。
3. 重試測試：前失敗後成功 → 回 `llm`；全失敗 → `offline_fallback` 且 `on_attempt_fail` 收到正確 code。
4. 以 `max_attempts=3` 對 J45.909 實跑一次（真實 scrape＋本地 LLM），記錄最終 source 與（若 fallback）`fallback_reason`；貼證據於 SUMMARY（接受偶發，不強制一定要 llm 成功）。
5. `git diff --stat` 僅涉及：`src/visual/icd10_enrichment.py`、`src/visual/firecrawl_grounding.py`、`scripts/eval_grounding_quality.py`、新／既有測試檔；**未改** `golden/`、`primary_care_36_catalog.json`、manifest。
6. 執行前後 `golden/` SHA-256 與 catalog hash 不變。

## 5. §讨论项（agy 於 PLANCHECK 回覆）
- D1：重試＋記錄原因放在共享 `enrich_with_llm`（可選參數），還是只放 clinicbrain 的 `firecrawl_grounding`（共享層完全不動）？Claude 傾向前者（可選參數、預設不變，三呼叫端零影響），請評估哪個對既有測試衝擊最小。
- D2：`max_attempts` 預設與上限（Claude 建議管線用 3）；每次重試是否共用同一鎖週期以免反覆搶 8080。
- D3：強化 prompt 禁詞句是否只加在 58 grounded prompt（不動共享 `build_llm_prompt`）。
