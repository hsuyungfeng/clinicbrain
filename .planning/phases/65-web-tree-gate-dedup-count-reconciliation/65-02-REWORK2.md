# 65-02 第二次返工（Claude 核實回歸）

回歸：`tests/test_general_all_and_new_clinic.py::test_generalize_all_script_migrates_and_dedups_idempotently` 在 80e6c25（Phase 65 之前）通過，在 90c73a4 失敗：`assert report1["faq_cache"]["deduped"] == 1`，實際 0。

根因（已重現）：`group_semantic_duplicates` 只以 `topic_key` 分群，忽略 `clinic_id`。
- 輸入：同一問題「肉毒施打後多久有效？」、同 topic_key `botox`，一筆 clinic_id=`3503190424`、一筆 clinic_id=None
- 結果：kept=1, skipped=1
- 但 faq_cache 的唯一鍵是 `UNIQUE(clinic_id, topic_key, question)`，不同 clinic_id 本來就是不同列。現在的去重會把診所專屬 FAQ 靜默丟掉，這是資料遺失，比計數問題嚴重。

必須修正：
1. 批次內去重的分群鍵改為 `(clinic_id, category, topic_key)`；與既有 approved 的比對也必須限定同一 clinic_id（`IS ?` 比對）。
2. 不得因為相同或相似問題而跨診所合併列。
3. 新增測試：(a) 同問題不同 clinic_id 兩列都保留（kept=2, skipped=0）；(b) 同 clinic_id、同 topic_key 的同義問題仍合併（保留既有 65-02 返工的正例）。
4. 修正後全跑：`.venv/bin/python -m pytest tests/test_general_all_and_new_clinic.py tests/test_faq_semantic_dedup.py tests/test_tree_gate_visibility.py -q` 必須全綠；並附 `pytest tests/ -k "faq or dedup or upsert" -q` 結果（列出失敗項及是否與本次有關）。
5. 36 筆副本重放數字若因分群鍵改變而變動，更新 SUMMARY 並附輸出。
6. 只改 Plan 02 範圍；不寫正式 clinic.db。Commit：fix(faq): scope semantic dedup to clinic_id to avoid cross-clinic row loss，結尾 Co-Authored-By: Claude Haiku 5.5 <noreply@anthropic.com>。
7. SUMMARY 新增「第二次返工」節，誠實標示回歸與修正前後測試輸出，回報 wB:p1。
