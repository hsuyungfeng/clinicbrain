# 59-PLANCHECK：萃取失敗記錄原因＋自動重試審查報告

> **審查日期**：2026-11-29 18:06 CST  
> **審查人員**：agy (Plan Checker)  
> **審查對象**：`/home/hsuyungfeng/DevSoft/clinicbrain/.planning/phases/59-grounding-retry-reason/59-PLAN.md`  
> **操作原則**：嚴格唯讀審查，不改程式、不 commit、不碰真值、不寫 DB。

---

## 審查結論：【PASS】

本計畫針對 Phase 58 `J45.909` 退回 `offline_fallback` 之根因（LLM 偶發輸出禁詞 `forbidden_phrase` 且原因被吞掉），以「可選參數向後相容」方式擴充 `enrich_with_llm`，兼顧既有三個呼叫端相容性、可追溯性與實盤鎖安全，**無阻斷項，結論為 PASS**。

---

## 阻斷項（Blocking Issues）
* **無阻斷項（None）**。

---

## §5 討論項（D1–D3）回覆

### D1：重試＋記錄原因放在共享 `enrich_with_llm` vs 只放 `firecrawl_grounding`？
* **建議**：**放在共享 `enrich_with_llm`（以可選參數 `max_attempts: int = 1`、`on_attempt_fail: Optional[Callable[[str], None]] = None`）**。
* **依據（見 `59-PRECHECK.md`）**：既有三個呼叫端皆為雙元組解包 `out, origin = enrich_with_llm(entry, fn)` 且不傳可選參數；預設 `max_attempts=1` 與 `on_attempt_fail=None` 確保預設行為與既有測試 100% 零衝擊，同時 `scripts/enrich_icd10_primary_care.py` 也能立即獲得 `logger.warning` 失敗 code 紀錄。

### D2：`max_attempts` 上限與鎖週期
* **建議**：
  1. 58/59 管線呼叫端使用 `max_attempts=3`，並在 `enrich_with_llm` 內加入防呆邊界（如 `max(1, min(int(max_attempts), 5))`），防止無界重試。
  2. **維持「每次 attempt 獨立取放鎖」**（沿用 `firecrawl_grounding._default_locked_llm_call` 的結構），不將整個 3 次重試迴圈包在同一把鎖內，以免長時間獨佔 `:8080` 阻擋即時病人諮詢端。

### D3：強化 prompt 禁詞句是否只加在 58 grounded prompt？
* **建議**：**同意**。只附加於 `firecrawl_grounding._build_grounded_prompt()` 末端（強調嚴禁「根治／保證／百分之」及阿拉伯數字），不動共享 `build_llm_prompt()`，將風險限縮於 58/59 管線。
