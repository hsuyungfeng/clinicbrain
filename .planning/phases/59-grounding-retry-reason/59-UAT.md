# 59-UAT：萃取失敗記錄原因＋自動重試（Phase 59 獨立驗收）

> 驗收者：Hermes（Tester）｜驗收日期：2026-11-29（CST）
> 專案：`/home/hsuyungfeng/DevSoft/clinicbrain`（絕對路徑）
> 獨立驗收模式：**只驗不改**、不 push、不重啟、不碰 `golden/`／`blind/`／`primary_care_36_catalog.json` 真值。
> 輸入：`59-PLAN.md`、`59-SUMMARY.md`
> 紅線遵循：全程讀取／mock／`tmp_path` 隔離；未寫 production DB、未發網路請求、未改真值。

---

## 驗收結果：7/7 全 PASS ✅

| # | 驗收項 | 結果 | 證據 |
| :--- | :--- | :--- | :--- |
| 1 | pytest `test_icd10_primary_care.py` + `test_firecrawl_grounding.py` 須 36 passed | **PASS** | `36 passed in 13.06s`（重跑 `36 passed in 12.56s`）。pytest 9.2.0 / Python 3.12.13。其中 `test_icd10_primary_care.py` 26 項、`test_firecrawl_grounding.py` 10 項 |
| 2 | `enrich_with_llm` 仍回 `(entry, source)` 二元組；`max_attempts=1`、`on_attempt_fail=None` 預設；三呼叫端不受影響 | **PASS** | 簽章 `def enrich_with_llm(entry, llm_call, max_attempts=1, on_attempt_fail=None) -> tuple[dict, str]`（`icd10_enrichment.py:643`）。三呼叫端：`firecrawl_grounding.py:218`（管線）、`scripts/enrich_icd10_primary_care.py:58`（未傳新參數）、`tests/test_icd10_primary_care.py:278/290/293/297`（二元組解包）皆維持原簽章與預設 |
| 3 | 回歸：既有 `test_icd10_primary_care.py` 二元組解包測試仍通過 | **PASS** | `test_icd10_primary_care.py` 26 項全通過（含 `test_llm_failures_fall_back_to_offline_source` L284 及 L278/290/293/297 的 `out, origin = enrich_with_llm(...)` 解包） |
| 4 | 重試語意：任一次通過即採用、全失敗才退 `offline_fallback`、上限有界（≤5） | **PASS** | 迴圈 `for attempt in range(1, attempts+1)`，任一次 `validate_summary` ok → `break`（L677）；`if summary is None: return enrich_entry(entry), "offline_fallback"`（L694）。上限 `attempts = max(1, min(int(max_attempts), 5))`（L654），硬上限 5 |
| 5 | 候選三檔 `extraction_source=llm` 且 `fallback_reason=None`（J45.909 不再 fallback） | **PASS** | 三檔皆 `extraction_source: llm`、`fallback_reason: None`、`status: candidate`、`applied: False`。`git diff` 確認 `icd-j45909-asthma.json` 由 Phase 58 的 `offline_fallback` 版改為 `llm` 版（重試 `max_attempts=3` 生效之印記） |
| 6 | `sha256sum` catalog 與 golden 與 59-SUMMARY 記載一致（真值未變） | **PASS** | `primary_care_36_catalog.json` = `2c0c5d8f525fb1da344c5e348e028b20ae501752afea78e3b5d226beed5eb726`；`tree_blueprints_49.json` = `c793cc354fcb9ed6e8e94914fbfcfe6b553928c37b6a2706c6ac83df4d128402`——皆與 SUMMARY 記載相同，`git diff` catalog/golden 為空 |
| 7 | 報告 `reports/grounding/20261129.md` 有「真·原文接地率」欄位 | **PASS** | Markdown 第 6 行「**真·原文接地率（`llm`）**：100.00%（3/3，離線備援 `offline_fallback`：0 筆）」；明細表含 `萃取來源 (fallback_reason)` 欄 |

---

## 讀碼細節（支持 Check 4 / Check 5）

- **`enrich_with_llm`（`icd10_enrichment.py:643–701`）**：維持二元組回傳。失敗時精細區分 `llm_call_error`（L663）、`parse_error`（L670）、或 `validate_summary()` 具體 `code`（L678）。每次失敗以 `logger.warning` 記錄 code（L680-686，不含原文）並呼叫 `on_attempt_fail(code)`（L687-691）。全迴圈走完才於 L694 退回 `enrich_entry` 離線種子（仍標 `"offline_fallback"`）。
- **`firecrawl_grounding.py:187–226`（`extract_and_validate_candidate`）**：`max_attempts: int = 3`（L198，管線預設）。收集 `fail_codes.append` 於 `on_attempt_fail`，並於 L224-226 寫 `fallback_reason = fail_codes[-1]`（僅當 `extraction_source == "offline_fallback"` 時；成功為 `None`）。L241 寫入候選 payload 新欄位 `fallback_reason`。
- **`scripts/enrich_icd10_primary_care.py:58`** 與 **`tests`** 兩端未傳新參數 → 完全維持 `max_attempts=1`／單次行為。

---

## 獨立評語

### (A) 重試上限與 8080 鎖佔用是否安全？——安全，設計合理

- 跨行程 `8080` 互斥鎖（`acquire_llm_8080_lock`，`timeout=120s`）與 `GENERATION_LOCK` 是在 **`_default_locked_llm_call` 內逐次申請**（`firecrawl_grounding.py:182-184`），**並非持有整段重試迴圈**。即每次重試 = 一次「申請鎖 → 呼叫（≤120s）→ 釋放」。
- 因此共享 `:8080` 不會被單筆候選連續霸占；`TWstock`／`doctor-toolbox` 等其他等待 `:8080` 的工作會在兩次重試之間取得服務，無死鎖風險。
- 函式層級 `max(1, min(int(max_attempts), 5))` 是**硬上限 5**，即使呼叫端傳入 `max_attempts=100` 也不至於失控；管線實際用 3。每次重試上限有界，最坏情境單筆候選約 3×120s 量級，可接受。
- **小提醒（非 defect）**：鎖是「逐次」申請而非「共用同一鎖週期」（`59-PLAN` D2 之問），故每次重試都付出一次跨行程鎖申請的 overhead；正確性無虞，僅微增等待。若 `llama-server` 首次就卡住，該筆候選仍須耗至約 120s 才進入下一次重試——但鎖會釋放，不會拖垮其他程序。整體安全。

### (B) `fallback_reason` 可追溯性是否足夠？——足夠，附一處微小妥協

- **足夠之處**：每次萃取失敗皆以 `logger.warning` 記下 code（`llm_call_error`／`parse_error`／`validate_summary` 的 `summary_schema`／`summary_length`／`arabic_digit`／`forbidden_phrase`／`dosage_or_price`），不含原文，符合既有「不洩漏原始輸出」原則；候選檔 `fallback_reason` 記錄最後一次失敗 code；報告以 `llm_grounded_count`／`fallback_count`／`llm_grounding_rate` 拆分計數並明列明細。故「為何退回、退回到哪」可完整追溯。
- **微小妥協**：候選 `fallback_reason` 只存 `fail_codes[-1]`（最後一次 code），**非完整失敗史**。若 `max_attempts=3` 下三次皆敗，第 1、2 次 code 不會落在候選檔——但執行期的 `logger.warning` 已逐次留下完整軌跡，需要時仍可從 log 復原。可接受。
- **本次實證**：三檔皆 `extraction_source: llm`、`fallback_reason: None`（J45.909 在 Phase 58 退回 `offline_fallback`，本次因重試改成功）。重試路徑在真實 scrape＋本地 LLM 下確有實效（SUMMARY 記載 `J45.909 result: llm`）。

### (C) 病患適合性（承 Phase 58 延續）

- 三檔仍為 `candidate`／`applied: false`，**未自動入庫、未自動算動畫**——重試只提高「真·原文接地」機率，內容仍需醫師人工審核（`59-PLAN` T3 紅線）。目前三檔皆走 `llm` 接地（NHS 原文），品質優於 Phase 58 的離線備援，但仍屬待審草稿。

---

## 安全與不變性核記

- **`clinic.db` 未受本輪影響**：mtime 仍為 `2026-11-29 11:07:27`（早於本 session 執行期，與 Phase 58 相同）→ 為 clinicbrain live service 當日稍早既有改動，非本輪寫入。
- **真值未變**：`golden/` 與 `primary_care_36_catalog.json` 的 `git diff` 為空、SHA-256 全程一致。
- **預期內的改動**：`icd-j45909-asthma.json`（重試由 `offline_fallback` 改 `llm`）、`reports/grounding/20261129.{json,md}`（更新出 `llm_grounding_rate`）——皆為 Phase 59 功能之預期產出。
- **git 改動範圍**（僅 `59-PLAN` Check 5 允許檔）：`icd10_enrichment.py`（+54/-13 區）、`firecrawl_grounding.py`（+19/-1）、`eval_grounding_quality.py`（+23/-2）、`tests/test_firecrawl_grounding.py`（+149/0）。未 commit、未 push。

---

## 整體結論

Phase 59「萃取失敗記錄原因＋自動重試」六項驗收（plan Check 1–6）加独立评语，**全部 PASS**。新功能（`max_attempts`、`on_attempt_fail`、`fallback_reason`）皆以「可選參數、預設不變」方式接到共享 `enrich_with_llm`，既有三呼叫端與 26 項回歸測試零影響；重試上限硬界 ≤5、8080 鎖逐次申請釋放、無死鎖；`fallback_reason` 可追溯（含 per-attempt log）。**未改任何真值、未写 production DB、未 push、未重啟**。

> 交付檔案皆 **untracked**（未 commit）：`src/visual/icd10_enrichment.py`、`src/visual/firecrawl_grounding.py`、`scripts/eval_grounding_quality.py`、`tests/test_firecrawl_grounding.py`、`data/icd10/_candidates/icd-j45909-asthma.json`、`reports/grounding/20261129.{json,md}`。
