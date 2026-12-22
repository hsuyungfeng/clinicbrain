# 65-02 重新設計：審核端分群（不丟列）＋ LLM 意圖判斷（兩者併用）

由使用者於 2026-12-04 核定。取代 REWORK、REWORK2、REWORK3 中「入庫時相似度跳過新列」的做法。

## 設計原則
1. 不因相似而丟棄任何新列（pending 或 approved 都不因相似度被跳過）。醫療內容遺失比重複更糟。
2. 相似列以「分群」標記，供審核者一次看到同主題的一組。
3. 分群建議來源兩種，並記錄於資料庫：
   - lexical：正規化 + 同義詞表 + 3-gram（既有 faq_dedup.py），分數 ≥ 0.8 才建立連結
   - llm_intent：本地 LLM 只判斷「兩個問題的意圖是否相同」，不判斷答案；輸出嚴格 JSON `{"same_intent": true|false}`；任何錯誤、逾時或格式不符一律視為 false
4. 分群範圍限定同 clinic_id（IS ?）、同 category、同 topic_key；跨範圍不分群。
5. 分群只是建議，不改變 review_status，不自動核准或拒絕。

## 資料結構
- 新表 `faq_cluster_link`（CREATE TABLE IF NOT EXISTS，同步寫入 clinic_schema.sql）：
  `faq_id_a`, `faq_id_b`, `method`（lexical|llm_intent）, `score`（float，lexical 為 3-gram 值，llm 為 1.0 或 0.0）, `judged_at`，主鍵 (faq_id_a, faq_id_b, method)，faq_id_a < faq_id_b。
- 分群 id 由連通元件計算（union-find），在查詢時算出，不寫入 faq_cache。

## 實作要求
A. upsert_faqs：移除「相似即 continue 跳過」的邏輯（批次內與既有列皆然）。唯一鍵 (clinic_id, topic_key, question) 的既有行為不變。新列照常寫入。
B. 寫入後，對同 (clinic_id, category, topic_key) 內新列與既有 pending/approved 列建立 lexical 連結；達門檻才寫入 faq_cluster_link。
C. llm_intent：預設關閉，以參數 `enable_llm_intent=False` 控制；只對 lexical 未連結、但同 topic_key 的配對送 LLM 判斷（限制每批最多 N 對，預設 N=50，超過則略過並記錄）。LLM 呼叫用既有 local_llm_call，逾時 60 秒。
D. 所有判斷（含 false）都寫入 faq_cluster_link 或日誌，方便稽核。
E. 回傳值：維持 3-tuple（D2 限制）；return_stats=True 時回傳 dict，新增 `clustered_links` 取代原 `dedup_skipped`（dedup_skipped 固定為 0 並保留欄位以相容）。
F. 提供讀取函式 `get_faq_clusters(conn, clinic_id, category, topic_key)` 回傳分群清單，供審核工具使用。審核 CLI 的 list 可選 `--clusters`（若實作成本過高，可先只提供函式與測試，列為後續）。

## 驗收（以 scratch/p65_replica_clean2 的 27 筆新列為樣本）
1. 27 列全部保留（列數不變），review_status 不變。
2. 以 lexical 加 LLM（用 mock 或實際本地 LLM，兩者都要記錄）分群後，以下六組各自為同一群：
   - {1659,1664,1676}、{1661,1667,1673,1680}、{1666,1674,1677,1681}、{1669,1671,1679}、{1660,1684}、{1662,1683}
3. 以下不得同群：1672 與 {1660,1684}；1685 與 {1675,1678}。
4. 測試：tests/test_faq_semantic_dedup.py 改寫為分群測試；新增 LLM 判斷的 mock 測試（true、false、逾時、非 JSON 三種）；新增「相似列不被跳過」測試。
5. 既有測試基準比對（worktree 基準 + 複製 clinic.db + --continue-on-collection-errors）新增失敗必須為零。
6. 正式 clinic.db 不得寫入，sha256 須為 cec0b79ab3ae7a5064d4aeb627cb9643b5d1ba7b8cffe83af51bd12da69b3a73。只寫副本（scratch/p65_cluster/）。
7. 若 LLM 實際判斷與上述六組不一致，列出差異與 LLM 原始輸出，不得為了通過而改判斷規則。

## 交付
- Commit：feat(faq): cluster similar questions for review instead of dropping rows，結尾 Co-Authored-By: Claude Haiku 5.5 <noreply@anthropic.com>
- 更新 65-02-SUMMARY.md（新增「重新設計」節），逐條對照本規格，回報 wB:p1。
- 明確說明：ffb5220 的 pending 去重擴大已不再使用；dedup_skipped 固定為 0。
