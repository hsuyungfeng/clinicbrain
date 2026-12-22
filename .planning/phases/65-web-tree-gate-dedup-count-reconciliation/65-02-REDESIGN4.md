# 65-02 第四輪：LLM 意圖判斷 prompt 改版並完整重跑 backfill（Claude 指示）

第三輪結果（已獨立核對）：
- 完全正確：{1659,1664,1676}、{1661,1667,1673,1680}、{1660,1684}
- 不完整：{1666,1674,1677,1681} 缺 1681；{1669,1671,1679} 缺 1671
- 未合併：{1662,1683}
- 不誤併：1672 與矯正群、1685 與假牙群，均通過
- judgements.csv 只有問題文字與判斷，缺 faq_id 與詞面分數，規格不完整

本輪目標：改進判斷品質，但**判準必須通用**，不得為了這 27 筆樣本調整 prompt 或預期清單。

A. Prompt 改版（通用判準）：
   - 要求模型分別抽取兩個問題的「治療／主題對象」與「詢問面向」（例如：原理、適應症、過程、照護、風險、費用、效果、時機），再比較兩者是否相同。
   - 只有「對象與面向都相同，或僅措辭不同」才判為 same_intent=true。
   - 模型輸出嚴格 JSON：{"subject_a":"","subject_b":"","aspect_a":"","aspect_b":"","same_intent":true|false}。
   - 解析失敗、逾時（60 秒）、例外一律視為 false，並記錄原因。
   - prompt 文字中不得出現任何本批樣本的問題或答案內容。

B. 不得改動的部分：
   - 詞面層 ≥ 0.8 直接連結的規則不變。
   - 所有同 (clinic_id, category, topic_key) 內配對都送 LLM，不得以任何詞面分數過濾。
   - 連通元件分群、cluster_id 取群內最小 faq_id。

C. 稽核檔（必須修正）：scratch/p65_cluster/judgements.csv 欄位為：faq_id_a, faq_id_b, question_a, question_b, lexical_score, subject_a, subject_b, aspect_a, aspect_b, same_intent, parse_status, judged_at。每一對都要寫，包括 false 與失敗。

D. 完整重跑：在 scratch/p65_cluster 的副本上，先清空 faq_cluster_link 再完整 backfill，不得沿用舊結果。

E. 驗收（以下為驗收清單，不得改寫）：
   - 六組應同群：{1659,1664,1676}、{1661,1667,1673,1680}、{1666,1674,1677,1681}、{1669,1671,1679}、{1660,1684}、{1662,1683}
   - 不得同群：1672 與 {1660,1684}；1685 與 {1675,1678}
   - 若未全部達成，**如實回報**：列出未達成的對、該對的 LLM 完整原始輸出與抽取欄位，不得修改 prompt 去湊結果，也不得修改清單。

F. 回報必須包含：
   - 總對數、same_intent=true 數、parse_failure 數、timeout 數
   - 實際分群成員（逐群）
   - 驗收清單逐項 PASS/FAIL
   - 未達成對的原始輸出
   - 本次 prompt 全文（附於 SUMMARY）

G. 正式 clinic.db 禁止寫入；sha256 須為 cec0b79ab3ae7a5064d4aeb627cb9643b5d1ba7b8cffe83af51bd12da69b3a73。
H. Commit：fix(faq): generic subject/aspect intent prompt and full auditable backfill，結尾 Co-Authored-By: Claude Haiku 5.5 <noreply@anthropic.com>。
I. 更新 65-02-SUMMARY.md「第四輪」節，回報 wB:p1。
