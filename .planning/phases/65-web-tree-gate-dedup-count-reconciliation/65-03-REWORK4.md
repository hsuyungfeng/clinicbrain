# 65-03 第四次返工：provenance 未接線（Claude 核實）

核實結果：
- 乾淨副本實跑有效：processed=13、skipped_unchanged=0；sum(faq_inserted)=49、sum(page_faq_deltas)=49、副本 FAQ 列數 1623→1672（差 49）。計數對帳一致。
- 但 faq_provenance 在副本中不存在，原因：批次路徑未傳 source_url。`src/scraper/distill_pipeline.py` 第 290 行 `upsert_faqs(conn, rows, source_type="web_upload", commit=True)` 沒有 source_url 參數，因此 `_record_provenance` 永遠不會寫入。Plan 03 的 must_haves「provenance 記錄首次與最近來源」未達成。

返工範圍（只限 Plan 03）：
A. `distill_site_content` 接收的 `source_url` 必須傳入 `upsert_faqs(..., source_url=source_url)`。確認 `_record_provenance` 在 INSERT、UPDATE、unchanged 三條路徑都被呼叫。
B. 測試：經由 distill_site_content（mock LLM）寫入一頁後，faq_provenance 有該頁 URL；同一 FAQ 由第二頁再寫入，touch_count=2 且 last_touch_url 為第二頁。
C. 在乾淨副本（scratch/p65_replica_clean 的新複製，清空 web_research_cache）上再跑一次完整實跑，產出新的 run.log，逐頁對照：faq_inserted、page_faq_delta、provenance 首次來源數、touch_count>1 的 UPDATE 數，並給總數。
D. 若 provenance 總列數 ≠ 副本新增列數 + 被 UPDATE 命中的既有列數，列出不一致的 faq_id。
E. 正式 clinic.db 不得寫入，sha256 應保持 cec0b79a…（執行前後皆核對）。
F. 不得修改測試門檻讓結果通過。Commit：fix(faq): pass source_url through distill path to record provenance，結尾 Co-Authored-By: Claude Haiku 5.5 <noreply@anthropic.com>。
G. 更新 65-03-SUMMARY.md（新增「第四次返工」節），回報 wB:p1。
