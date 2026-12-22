# 65-02 第三次返工：去重範圍擴大到待審列（Claude 指示）

問題（已由 clean2 副本的 27 筆新增列證實）：
目前去重只比對「同一頁批次內」與「已核准（approved）列」。同一主題的重複來自不同頁面，且全部是 pending，因此互相比對不到。例如：
- 人工植牙：id 1659（mydent.tw/）、1664（dc/1）、1676（dc/5）
- 牙齒美白：1661、1667、1673、1680（分屬 4 個頁面）
- 牙周病：1666、1674、1677、1681
- 全口重建：1669、1671、1679
- 牙齒矯正：1660、1684；全瓷冠：1662、1683

範圍（只限 Plan 02）：
A. 去重比對範圍改為：同一 clinic_id（IS ?）、同 category、同 topic_key 下的「所有待審（pending）與已核准（approved）列」，以及本批內的新列。
B. 比對到既有 pending 列視為重複時：保留既有列，新列計入 dedup_skipped，不刪除、不改寫既有列。
C. 去重仍只在合規檢查之後執行；不得改合規規則；不得刪除任何既有列。
D. 同義判定：沿用 DENTAL_SYNONYM_MAP 與 3-gram；如需第二層，可選用本地 LLM 只判斷「問題意圖是否相同」（不判斷答案），結果必須寫日誌；未經驗證前預設關閉。
E. 驗收樣本：以 scratch/p65_replica_clean2/clinic.db 的 27 筆新增列（faq_provenance 所列）作為標準。必須滿足：
   - 應合併群（各群至少保留 1 筆）：{1659,1664,1676}、{1661,1667,1673,1680}、{1666,1674,1677,1681}、{1669,1671,1679}、{1660,1684}、{1662,1683}。
   - 不得合併：1672（隱形矯正是如何移動牙齒的？）與 1660、1684 不同群；1685（活動假牙）與 1675、1678 不同群。
   - 在副本上重放時，輸出每組的保留者與被跳過者、相似度與判定依據，附於 SUMMARY。
F. 測試：tests/test_faq_semantic_dedup.py 新增「跨批次、待審列」的正例與反例，並保留既有 3-tuple 與跨診所測試。修正前後輸出附於 SUMMARY。
G. 不得寫入正式 clinic.db（sha256 須維持 cec0b79a…）。只寫副本。
H. 基準比對：沿用既有方法（worktree 基準 + 複製 clinic.db + --continue-on-collection-errors），新增失敗必須為零。
I. Commit：fix(faq): extend semantic dedup to pending rows across pages，結尾 Co-Authored-By: Claude Haiku 5.5 <noreply@anthropic.com>。
J. 更新 65-02-SUMMARY.md（新增「第三次返工」節），回報 wB:p1。
