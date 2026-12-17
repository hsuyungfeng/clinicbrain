# Phase 75 PLANCHECK

日期：2026-12-17
審查對象：`.planning/phases/75-faq-placeholder-autofill-deadlock/75-PLAN.md`（repo `/home/hsuyungfeng/DevSoft/clinicbrain`，branch `main`）
結論：**PASS**（依以下 Q1–Q3 答案定稿後即可執行 T1–T3）

## 阻斷項（B#）

- 無（0 項）。

## 討論項（D#）

- **D1**：`75-PLAN.md` 第 1 節列出 Q1–Q3 待確認問題，答案如下，回寫計畫後即可執行。

## Q1–Q3 明確回答（附程式碼與實測依據）

### Q1：採用修法 (a) 及其模組相依與消費端

- **結論**：採 **(a) 讓 `is_answer_thin` 辨識 `_DEFAULT_PLACEHOLDER_ANSWER`**。
- **理由**：
  - 相比 (b) 改寫空字串（需逐一檢查審核介面、匯出、RAG 檢索對空字串的相容性，且無法涵蓋既有 200 筆）與 (c) 改以 `source_type`/`metadata` 標記（需改動篩選與多個消費端），(a) 只須擴充單一判斷函式 `is_answer_thin`，即可同時修復未來寫入與既有 200 筆，風險最低。
- **模組相依與常數位置**：
  - 實測 `import src.pageindex.answer_generator` 與 `import src.batch.gap_checker` 無循環 import，但為維持分層潔淨（`pageindex` 不應反向依賴 `batch`），建議將佔位常數 `GAP_PLACEHOLDER_ANSWER` 定義於 `src/pageindex/answer_generator.py`，再由 `src/batch/gap_checker.py` 匯入作為 `_DEFAULT_PLACEHOLDER_ANSWER`。
- **消費端清單**：`is_answer_thin` 為唯一判斷來源，以下消費端皆透過呼叫 `is_answer_thin` 自動生效，無須額外修改呼叫端：
  1. 批次補齊選取：`src/pageindex/batch_answer_job.py:57`
  2. Web 介面「待補齊」旗標：`src/api/routes/admin/faq_review.py:112`（另有 8 處 `src/api/routes/admin/*.py` 路由匯入該函式）
  3. 生成端覆蓋保護：`src/pageindex/answer_generator.py:225`

### Q2：既有 200 筆空殼的處置

- **結論**：採修法 (a) 後，既有 200 筆 `pending` 列的 `answer` 本身即為該 52 字佔位常數，`is_answer_thin` 會直接回傳 `True`，**無須進行一次性資料庫回填**，亦不涉及「修改醫療內容」或改寫 `clinic.db`。

### Q3：`generate_answer_for_faq:225` 的覆蓋保護安全性

- **結論**：**不會誤判**。`src/pageindex/answer_generator.py:225` 以 `not overwrite and not is_answer_thin(question, answer)` 保護已有內容的草稿；`is_answer_thin` 僅對 `answer.strip() == GAP_PLACEHOLDER_ANSWER`（精確字串比對）回 `True`，任何已有實質內容（≥ 30 字且非該固定佔位字串）的草稿皆會回 `False` 而受到覆蓋保護。
