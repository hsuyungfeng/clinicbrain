# 65-02 第二輪重做：分群必須實際運作（Claude 核實後退回）

核實結果：scratch/p65_cluster/clinic.db 的 faq_cluster_link 為空，27 筆沒有任何分群。原因：
1. 分群只在寫入新列時觸發，驗收沒有實際跑分群。
2. 比對用原始字串 3-gram、門檻 0.8，未套用同義詞正規化，與前幾次失敗原因相同。
3. LLM 意圖判斷預設關閉，等於沒有功能；使用者核定為「兩者併用」，驗收時必須開啟。
4. 程式把分群連結數寫進 dedup_skipped，語意錯誤。
5. 資料表欄位與規格不一致。

規格：
A. 比對輸入一律用 normalize_question 後的文字（含牙醫同義詞表）。
B. 詞面層：同 (clinic_id, category, topic_key) 內配對，3-gram ≥ 0.8 直接連結（method=lexical）。
C. LLM 意圖層（驗收時必須開啟，enable_llm_intent=True）：對同群內未被詞面連結、且 3-gram ≥ 0.2 的配對送本地 LLM，只判斷「兩個問題的意圖是否相同」，回傳嚴格 JSON {"same_intent": true|false}；逾時、非 JSON、例外一律視為 false。每對判斷結果（含 false）寫入 faq_cluster_link 的稽核紀錄或日誌。
D. 回填函式 backfill_faq_clusters(conn, clinic_id, category, topic_key, enable_llm_intent)：對既有待審與已核准列重新計算，不依賴寫入時觸發。
E. 分群以聯集（連通元件）計算；cluster_id 取群內最小 faq_id，確保穩定。
F. faq_cluster_link 欄位依 REDESIGN 規格：成對 (faq_id_a < faq_id_b, method, score, judged_at)，主鍵 (faq_id_a, faq_id_b, method)。
G. dedup_skipped 固定為 0；不得把連結數寫入任何既有統計欄位。
H. 驗收（scratch/p65_cluster 副本，27 筆）：
   - 列數不變（1650）。
   - 實際執行 backfill，輸出每組成員、每對 LLM 原始輸出。
   - 六組應同群：{1659,1664,1676}、{1661,1667,1673,1680}、{1666,1674,1677,1681}、{1669,1671,1679}、{1660,1684}、{1662,1683}。
   - 不得同群：1672 與 {1660,1684}；1685 與 {1675,1678}。
   - 若實際結果與上述不符，如實列出差異與 LLM 輸出，不得改判斷規則讓結果符合。
I. 測試：LLM 三種失敗情境（true、false、逾時/非 JSON）；backfill 能補上寫入前已存在的列；分群為連通元件。
J. 正式 clinic.db 不得寫入，sha256 須為 cec0b79ab3ae7a5064d4aeb627cb9643b5d1ba7b8cffe83af51bd12da69b3a73。
K. Commit：fix(faq): make intent clustering effective with normalized input and backfill，結尾 Co-Authored-By: Claude Haiku 5.5 <noreply@anthropic.com>。
L. 更新 65-02-SUMMARY.md（新增「第二輪重做」節），附實際分群輸出，回報 wB:p1。
