# 差距分析：「24/7 AI 客服 + IR 醫療動畫預生成」行銷自動化藍圖 vs. clinicbrain 現況

- 日期：2026-12-02
- 狀態：草稿（僅讀取程式與文件，未執行測試、未修改程式）
- 對照來源：外部藍圖全文（以下簡稱「藍圖」）
- 驗證方式：以 `grep` 與檔案閱讀確認；標註「未驗證」者代表尚未實際執行。

---

## 0. 決策紀錄（2026-12-02）

| 項目 | 決策 | 狀態 |
|---|---|---|
| P0-a AI 身分揭露 | 採用 | **已實作**：`src/general/disclaimer.py` 新增 `AI_DISCLOSURE_TEXT`，併入 `DISCLAIMER_TEXT` 與 `RED_FLAG_DISCLAIMER_TEXT`；新增 `tests/test_ai_disclosure.py`（4 項通過） |
| P0-b 紅旗升級通知 | 暫不需要 | 未實作 |
| P0-c 防竄改稽核（hash chain） | 不需要 | 未實作 |
| 第 2 節第 20 項 旁白音軌／轉換觸發欄位 | 不需要 | 不做 |
| 第 2 節第 18 項 動畫是否隨問答回傳 | 待確認 → 已驗證 | 已有（見第 2 節第 18 項） |
| 留資與對話同意 | 交由 doctor-toolbox.com 處理 | 不在本專案範圍 |

> 註：使用者回覆「a. add it / b. not necessary now / c. no need」，依 P0 三項順序解讀為 a＝AI 揭露、b＝紅旗升級、c＝防竄改稽核。

**AI 揭露的實作範圍**：本系統無 session 狀態，因此每則一般諮詢與紅旗回應都會附上揭露，等同「每次互動皆揭露」，比「僅首次揭露」更保守。

**既有測試狀態**：`tests/test_general_disclaimer.py`、`test_general_consult.py`、`test_api_general.py`、`test_reel_script.py`、`test_patient_compose.py` 全數通過。`test_query_disclaimer_field.py`（2 項）與 `test_phase12_acceptance.py`（5 項）共 7 項失敗，但**在還原本次改動後仍然失敗**，屬既有問題，與本次無關。原因初步判斷：`clinic.db` 的 SHA-256 已與 `prod.sha256` 基準不符（`clinic.db` 於 2026-12-02 10:03 已有修改，且 git 狀態顯示為已修改），加上 `data_level` 判定結果為 `general` 而非 `clinic`。這兩點需另行調查，本次不處理。

---

## 1. 結論

1. **核心架構已存在**。藍圖的「離線預生成 → 受約束 IR JSON → 前端向量渲染」與 clinicbrain 的 Phase 32–53 設計一致，且專案已有 1–400 筆資產與 398 筆雙層稽核，比藍圖描述的更完整。
2. **真正的缺口在治理與合規**：AI 身分揭露、對話同意、紅旗升級通知、防竄改稽核，這四項目前都沒有實作。
3. **藍圖中有數項不應採用**：個人化存活率試算、BANT 評分、療效用語、來源不明的統計數字。
4. **留資／CRM 已有分工**：`src/general/patient_consult.py` 註明「留資與預約由 doctor-toolbox.com 承接」。若要做留資，應先確認與 doctor-toolbox.com 的資料邊界，而不是在 clinicbrain 內另建 CRM 流程。

---

## 2. 逐項對照

判定代碼：**已有**＝現況已滿足；**修改採用**＝概念可用，需改寫；**缺口**＝需新增；**不採用**＝與專案規範或法規衝突。

| # | 藍圖主張 | clinicbrain 現況（檔案） | 判定 |
|---|---|---|---|
| 1 | 離線預批次生成動畫，避免即時生成延遲與語法錯誤 | 批次生成與審核：`scripts/generate_*`、`src/visual/`、`visual_assets` 表（審核狀態欄位） | **已有** |
| 2 | LLM 只輸出受約束 IR JSON，由前端渲染 | Typed IR 3 幕 × 8 秒，`src/visual/ir.py` 的 `validate_ir`，固定圖元於 `src/visual/blueprints.py`，渲染於 `src/web/static/visual_engine.js` | **已有** |
| 3 | 向量索引做運行時檢索 | 未使用 pgvector／ChromaDB；改用 SQLite FTS5 trigram（`page_index_fts`、`faq_cache_fts`、`nhi_catalog_fts`）與 `LIKE` 混合分流 | **已有（替代方案）**。不需為此引入向量庫，除非實測召回不足 |
| 4 | 雙欄 UI（左對話、右動畫）與 5 態狀態機 | 前端為 `src/web/static/app.js`（管理後台）與 `edu.html`／`edu.js`（獨立衛教頁）。尚無病患端對話＋動畫同步的雙欄頁 | **缺口**（中等工作量） |
| 5 | 紅旗偵測與緊急警示 | `src/general/red_flags.py` 偵測、`message_for_red_flag()` 產生文字；`consult.py`、`consult_jobs.py`、`patient_consult.py` 皆會呼叫 | **已有（偵測與文字）**；升級流程見第 6 節 |
| 6 | 紅旗命中時：中斷導流、通知值班人員、鎖定不可篡改稽核 | 命中後僅回傳警示文字。搜尋 `escalat`、`notify`、`audit` 無對應實作（`notify_flow_failure` 僅用於 Prefect 批次失敗） | **缺口**（高優先） |
| 7 | 不可篡改稽核日誌 | `sync_logs` 記錄同步事件，非對話稽核；無 hash chain | **缺口**（高優先） |
| 8 | 首次互動揭露「您正在與 AI 互動」 | 病患端輸出僅有醫療免責（`disclaimer.py`），無 AI 身分告知；無相關文字 | **缺口**（高優先） |
| 9 | 記錄對話前取得明確同意 | 目前**無對話持久化表**（`schema` 的 15 張表中無 consult／conversation 類），所以目前不會保存病患提問。此為隱私上的正面事實 | **已有（因不保存）**。若日後要保存，須先建同意流程 |
| 10 | 價格遮蔽 | `mask_prices()`／`deep_mask_prices()`，AGENTS.md §3 規定 | **已有** |
| 11 | 繁體中文輸出 | AGENTS.md §3；`opencc` 轉換；`disclaimer.py` 聲明 | **已有** |
| 12 | 黃金集唯讀、SHA-256 簽署 | AGENTS.md §3；`golden/`、`blind/` 目錄 | **已有**。藍圖無新增要求 |
| 13 | 預約導流 CTA | `patient_consult.py` 每則回覆附 `doctor-toolbox.com` 預約連結 | **已有** |
| 14 | 漸進式留資（LINE ID／電話） | 無。`patient_consult.py` 註明留資由 doctor-toolbox.com 承接 | **不建議在本專案實作**，待確認邊界（見第 7 節） |
| 15 | 雙向 CRM 同步（Salesforce／HubSpot） | 無。與 doctor-toolbox.com 的同步為 `src/sync/soap_sync_runner.py` 與 `src/api/routes/sync.py`，範圍是 SOAP 紀錄 | **不採用**（診所 CRM 非本專案定位，且 Salesforce／HubSpot 不符台灣診所常見工具） |
| 16 | 留存率試算（`calculated_retention_estimate`）與 `fat_retention_calculator_form` | 無 | **不採用**（見第 4 節） |
| 17 | BANT 線索評分、影片完成率回寫 CRM | 無 | **不採用**。BANT 屬銷售流程，與醫療衛教定位不符；若需行銷數據，應走匿名聚合（已有 `cache_stats` 模式） |
| 18 | 「對話 AI 解析意圖 → 向量檢索 → 推送 IR」 已驗證（2026-12-02）：`src/general/patient_consult.py` 的 `_cited_visual()` 依回答實際引用的推理樹與 FAQ 來源，附上已核准的 `visual`（同一療程一筆，任何例外回 `None`）；`src/general/consult_jobs.py` 另附 `videos`（已渲染 MP4 的公開下載資訊）。回應 JSON 因此已帶有動畫資料。**尚未確認**的是前端是否以雙欄同步播放，那屬於第 2 節第 4 項的缺口 | **已有**（回應帶動畫資料）；雙欄前端待做 |
| 19 | 醫療 MVP 以「自體脂肪移植」為例 | 專案目前涵蓋 400 筆健保疾病與多科藍圖，未包含脂肪移植 | **修改採用**。若要做，應依現有流程（推理樹 → 動畫草稿 → 醫師審核）新增療程，而非照抄範例 IR |
| 20 | IR 範例含 `narration_track`、`conversion_trigger` | 不做。決策：不需要旁白音軌與轉換觸發欄位（2026-12-02 確認） | **不採用（決策）** |
| 21 | 第 4 段 IR 範例中「提高存活率」「降低鈣化與硬化風險」 | 違反 AGENTS.md 醫療內容邊界與醫療廣告規範 | **不採用**，文字需改寫為中性衛教用語 |
| 22 | 兩階段醫療資訊（教育預覽 → 價值交換） | 無 | **不採用**。以「價值交換」換取留資，對醫療衛教有誘導風險 |

---

## 3. 藍圖的數據與引用

藍圖中的統計數字（92% 非營業時間、5 分鐘回應 21 倍、梅耶理論 1.39 效應值、Premier Roofing 20,100% ROI、轉換率 15–30%）**均未附原始來源**，且多數為行銷產業二手數據，其中 Premier Roofing 屬屋頂業，與醫療無關。

**建議**：不得放入任何病患端或診所對外文案。若需要論證，應另查原始論文與台灣醫療行銷規範。

---

## 4. 法規與規範

| 藍圖引用 | 適用性 | 建議 |
|---|---|---|
| EU AI Act 第 50 條（AI 揭露、C2PA 浮水印） | 歐盟規範，不直接適用於台灣診所 | 不引用。AI 身分揭露仍建議實作，作為產品設計，而非為了合規引用歐盟條文 |
| FDA CDS 指引、Criterion 3、PCCP | 美國規範，不適用於台灣 | 不引用。台灣相關為 TFDA 對醫療軟體的規定，需法務確認 |
| GDPR | 台灣不直接適用 | 改依《個人資料保護法》與病歷管理規範 |
| 竊聽法 | 藍圖引用美國各州法 | 台灣相關為《通訊保障及監察法》；若會保存對話才需同意流程，目前不保存 |
| 醫療廣告 | 藍圖未提及 | **必須遵守**：`醫療法`、衛福部醫療廣告規範。AGENTS.md 的價格遮蔽與無療效用語即為此目的。建議請法務確認 |

> 以上台灣法規為方向性提示，**具體條文須由法務或合規人員確認**，本文件不作法律意見。

---

## 5. 需新增的治理功能（建議）

依優先順序：

| 優先 | 項目 | 說明 | 估計 |
|---|---|---|---|
| P0 | AI 身分揭露 | 病患端首次回覆與對話視窗標頭加註「本服務為 AI 助理，非醫師」，文字需 `disclaimer.py` 統一管理 | S |
| P0 | 紅旗升級 | 命中紅旗時：保留既有警示文字，另寫入升級佇列並通知值班人員（可沿用 `notify_flow_failure` 的通道模式）。需先定義通知對象與回應時限 | M |
| P0 | 防竄改稽核 | 新增 `red_flag_audit` 表，每筆記錄以前一筆 SHA-256 串接（hash chain），僅存規則 ID、時間、升級狀態，**不存病患原文**（與 `patient_compose` 的隱私設計一致） | M |
| P1 | 病患端雙欄頁 | 左側問答（沿用 `patient_consult.py`），右側播放 `visual_assets` 的動畫。狀態機可簡化為 3 態：閒置、檢索中、播放中 | M–L |
| P1 | 對話同意（僅在保存時） | 若未來保存病患提問，須在首次提問前取得同意，並記錄同意版本 | M |
| P2 | 匿名行銷統計 | 沿用 `cache_stats` 模式，記錄療程頻次與動畫播放完成率（不含個人識別） | S |
| P2 | 旁白音軌 | 需評估 TTS 來源與審核流程，且旁白文字需同樣經醫師審核 | L |

---

## 6. 紅旗流程的現況細節（已驗證）

- 偵測：`detect_red_flag(query)` 於 `src/general/red_flags.py`。
- 呼叫點：`src/general/consult.py:136`、`src/general/consult_jobs.py:83`、`src/general/patient_consult.py`。
- 輸出：僅回傳 `message_for_red_flag(level, rule_id)`，並未傳遞給任何通知或佇列。
- `RedFlagMatch` 註解寫明「刻意不含命中字串或原始問句以保障隱私」，此設計應保留。

---

## 7. 待確認事項

1. **留資邊界**：`patient_consult.py` 指出留資由 doctor-toolbox.com 承接。需確認病患資料是否會經過 clinicbrain，以及雙方的資料處理責任。
2. **紅旗通知對象**：誰是值班人員？通知渠道（LINE、簡訊、後台佇列）？回應時限？
3. **法務確認**：醫療廣告用語（本文件第 2 節第 21 項）、AI 揭露的具體文字、紅旗升級是否屬於醫療服務範圍。
4. **脂肪移植療程**：是否要納入？若要，需由醫師提供推理樹內容，不得由 LLM 自行生成。
5. **向量檢索**：目前 FTS5 運作良好，是否真的有需要 pgvector？建議先以實際查詢失敗案例評估。

---

## 8. 不變更事項（護欄）

- 本次分析不修改任何程式、資料庫、`golden/`、`blind/`。
- 任何新增的病患端文字，須經 `disclaimer.py` 統一管理，並通過價格遮蔽與繁體中文檢查。
- 新增的醫療內容須經醫師審核（`visual_assets` 的 `review_status`），LLM 不得自行核准。

---

## 9. 下一步建議

1. 先處理 P0 三項（AI 揭露、紅旗升級、防竄改稽核），範圍小且與現有安全規範直接相關。
2. 就第 7 節的待確認事項，與診所及法務對焦後再排 P1。
3. 脂肪移植等新療程，依既有流程另開 Phase 規劃，並在 `.planning/` 建立計畫檔。
