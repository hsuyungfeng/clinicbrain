# 65-02 第三輪：LLM 判斷不得以詞面門檻過濾（Claude 核實後退回）

核實結果（scratch/p65_cluster，已獨立查表）：faq_cluster_link 僅 6 列、2 組：
- cluster-1661：1661、1667、1673、1680 ✔
- cluster-1664：1664、1676 ✔（但 1659 未加入）
- 未達成：牙周病 {1666,1674,1677,1681}、全口重建 {1669,1671,1679}、牙齒矯正 {1660,1684}、全瓷冠 {1662,1683}

原因：REDESIGN2 的 `sim ≥ 0.2` 門檻作為 LLM 送審閘門，使 0.0 至 0.19 的配對從未被 LLM 判斷。這是規格錯誤。LLM 應判斷「同一 topic_key 內所有配對」，詞面分數只能用來排序與日誌，不能用來排除。

修正規格：
A. LLM 意圖判斷對同 (clinic_id, category, topic_key) 內所有配對進行（不得以任何詞面門檻排除）。27 筆樣本約 350 對，允許耗時；若單對逾時 60 秒，視為 false 並記錄。
B. 詞面 ≥ 0.8 仍可直接連結（method=lexical），其餘一律交 LLM 判斷。
C. 每一對都要寫入稽核紀錄（faq_id_a, faq_id_b, lexical_score, llm_raw_output, same_intent, judged_at），不得只記錄 true 的配對。以 CSV 或資料表輸出完整稽核檔到 scratch/p65_cluster/judgements.csv。
D. faq_cluster_link 欄位依 REDESIGN 規格（成對、faq_id_a < faq_id_b、method、score、judged_at）；目前欄位 cluster_id/faq_id 不符規格，須改。
E. 驗收（同前）：六組應同群（1659 必須加入 {1664,1676}）；1672 與 {1660,1684}、1685 與 {1675,1678} 不得同群。若 LLM 判斷與預期不符，列出該對的原始輸出，不得改判斷規則或預期清單。
F. 回報內容必須包含：實際分群成員、判斷總對數、true 對數、逾時或非 JSON 的對數。
G. 正式 clinic.db 禁止寫入，sha256 須為 cec0b79ab3ae7a5064d4aeb627cb9643b5d1ba7b8cffe83af51bd12da69b3a73。只寫 scratch/p65_cluster。
H. Commit：fix(faq): judge intent for all same-topic pairs and log every judgement，結尾 Co-Authored-By: Claude Haiku 5.5 <noreply@anthropic.com>。
I. 更新 65-02-SUMMARY.md「第三輪」節，回報 wB:p1。
