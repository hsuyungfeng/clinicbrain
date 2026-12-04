# Phase 65 研究摘要：網路提煉品質修復

日期：2026-12-04　範圍：clinicbrain 網路提煉路徑（唯讀診斷，未改程式）

## 1. 推理樹為 0 — 根因（已實測）

- 位置：`src/scraper/distill_pipeline.py` 約 L281–L290。`category=general` 時，先呼叫 `_extract_procedure_meta`；回傳 `has_procedure=false` 即 `return result`，推理樹步驟不執行。
- 實測：`https://mydent.tw/dc/1`、`https://mydent.tw/dc/8` 皆得 `trees_attempted=0`、`errors=["skipped_no_procedure"]`；直接呼叫 `PROCEDURE_EXTRACT_PROMPT` 回傳 `{"has_procedure": false, ...}`。
- 可見性缺口：`scripts/run_web_research_batch.py` 只記錄 `trees=N`，`result.errors` 不寫入日誌或 `web_research_cache`。
- 第二個已知風險：`faq_llm:LocalLLMUnavailableError` 間歇出現（直接呼叫 LLM 正常），錯誤被包裝後未記錄，無法區分逾時與連線失敗。

## 2. 計數差異 37 vs 36 — 口徑問題（已實測）

- 批次以 `res.faq_written[0]`（inserted）逐頁加總；`upsert_faqs` 唯一鍵為 `(clinic_id, topic_key, question)`，同一問題跨頁出現時為 `UPDATE`，不計入 inserted。
- 重跑 `https://mydent.tw/dc/3`：`faq_written=(6, 1, 0)`，列數增加 6（與 inserted 一致，updated 另計）。
- `metadata.source_url` 只保存第一次寫入的頁面，因此逐頁數字無法直接對帳。
- 37 vs 36 的確切來源（哪一列被重複計入）尚未以每列來源證實，列為 Plan 03 的驗收項目。

## 3. 同義問題

- 試跑 36 筆中有明顯同義重複：「人工植牙」3 筆、「全口重建」4 筆、「牙齒矯正 / 齒列矯正」4 筆、「洗牙原理」2 筆（僅字面重複已被唯一鍵擋下，語意重複未被擋下）。
- 去重需要語意比對，但不得依賴外部服務；建議以正規化 + 字元 n-gram 相似度為第一層，本地 LLM 判定為選用第二層。

## 4. 設計決策（建議）

| 議題 | 建議 | 理由 |
|---|---|---|
| 推理樹閘門 | 保留閘門，但記錄拒絕原因；對 `has_procedure=false` 的頁面不強制生成樹，改由 FAQ 承擔 | 避免對非療程頁硬生樹；原因可審計 |
| 錯誤持久化 | 新增 `web_research_cache.errors`（JSON 陣列） | 不再只能看 count |
| 去重位置 | 寫入前、同一批次與既有 approved 同主題內比對 | 在審核者看到前擋下 |
| 去重門檻 | 正規化後相似度 ≥ 0.8 視為同義，保留較完整答案 | 需以 36 筆樣本校準，避免誤併 |
| 計數口徑 | 以資料庫列數差為準，並記錄每列的 `first_source_url` 與 `last_touch_url` | 直接對帳，消除猜測 |

## 5. 風險

- 去重過度會誤併不同問題（例如「洗牙後」與「洗牙原理」）；必須以樣本與人工檢查校準。
- 放寬樹閘門若不加限制會增加低品質樹；本計畫只改為可觀測與明確政策，不放寬合規閘門。
- 正式庫寫入仍全部禁止；驗證只用副本。

## 6. 待決事項

1. 對 `has_procedure=false` 的頁面：是否允許以「整頁摘要」生成樹？建議先不允許，待審核結果回饋。
2. 去重門檻 0.8 是否採用？建議以 36 筆樣本校準後再定。
