# Phase 75 PLAN：FAQ 佔位答案自鎖（autofill 看不見 gap 建立的空殼）

日期：2026-12-17　規劃：Claude　審查／預檢／執行：agy　驗收：Claude　狀態：PLANCHECK PASS，可執行

## 0. 背景（已查證，2026-12-17 Claude 實測）

Phase 74 修好了 gap 主題進入 FAQ 規劃的資料流，但 FAQ 仍不會產出。真正的阻塞在此。

### 缺陷：佔位答案長度超過「待補齊」門檻，autofill 一筆都挑不中

- `src/batch/gap_checker.py:63-66` 的 `_DEFAULT_PLACEHOLDER_ANSWER`：
  「此為系統依高頻診斷碼或近期醫療趨勢預先建立之待審衛教題目，請由本地模型自動補齊或醫師審核編修後再行發布。」
  **長度 52 字**。
- `src/pageindex/answer_generator.py:21` `THIN_ANSWER_CHARS = 30`；`is_answer_thin()`（`:79-93`）對非佔位題走
  `return len(a) < THIN_ANSWER_CHARS` → `52 < 30` 為 False → **判定「已有答案」**。
- `is_answer_thin` 另有佔位題分支，但其條件是題目以 `PLACEHOLDER_QUESTION_PREFIX = "【診所文件】"` 開頭；
  gap 寫入的題目（例「腦中風（腦梗塞塞）是什麼？」）沒有該前綴，故不走此分支。
- `_stage_autofill_answers`（`runner.py:580`，第 7 階段）本身啟用（`enable_autofill_answers` 預設 True），
  但其來源 `get_pending_unanswered_ids()`（`batch_answer_job.py:31`）以 `is_answer_thin` 篩選。

**Claude 實測**：

```text
THIN_ANSWER_CHARS = 30
len(placeholder_answer) = 52
is_answer_thin(q, placeholder) = False
get_pending_unanswered_ids(conn, limit=500) → 0 筆
```

### 自鎖鏈

1. gap 檢查建立 200 筆題目（40 主題 × 5 題），填入 52 字佔位文字。
2. autofill 以「< 30 字」挑選待補齊者 → **0 筆命中**。
3. 200 筆永遠停留 pending，佔滿 `max_pending=200`。
4. `_stage_plan_faq` 觸發 `faq_backlog_skip`，不再規劃新題目。
5. 空殼等不到答案，配額永不釋放。

佔位文字本身寫著「請由本地模型自動補齊」，卻因自身長度而使補齊機制看不見它。

### 影響面注意

`is_answer_thin` 是**共用判斷**，除批次外另有 9 處 API 路由 import（`faq_review.py:112` 以其決定
Web 介面「⚠️ 答案待補齊」旗標；`answer_generator.py:225` 以其決定是否拒絕覆蓋）。
其 docstring 明言「唯一來源：Web 介面旗標與批次補齊選取共用此判斷」——改動需同時顧及三個消費端。

## 1. 待確認問題（PLANCHECK 必須回答，答案回寫後才可執行）

- **Q1**：採哪一種修法？候選：
  (a) 讓 `is_answer_thin` 辨識 `_DEFAULT_PLACEHOLDER_ANSWER`（需處理模組相依方向：
      `answer_generator`（pageindex）是否可 import `gap_checker`（batch）？若會造成循環 import，常數應放哪裡？）
  (b) gap 檢查改寫入空字串 `""`（`is_answer_thin` 對空字串回 True），但須確認空答案是否破壞審核介面、
      匯出、RAG 檢索或其他讀取端。
  (c) 以其他可辨識標記（例如 `source_type` 或 `metadata`）標示佔位列，讓篩選改依標記而非長度。
  請依既有設計與影響面評估擇一，說明理由與需一併修改的消費端。
- **Q2**：既有 200 筆已寫入的空殼如何處理？它們的 `answer` 已是 52 字佔位文字。
  修法若只改未來寫入（如 (b)），這 200 筆仍不會被挑中。請確認是否需要一次性回填機制，
  以及該機制是否屬於「修改醫療內容」而需使用者授權。**本 phase 不得自行改寫這 200 筆**。
- **Q3**：`classify_draft` 對非佔位題一律回 `("question", q)`，`generate_answer_for_faq:225` 之後才用
  `is_answer_thin` 判斷是否拒絕覆蓋。若 Q1 選 (a)，請確認生成路徑不會因此把**已有實質內容**的草稿誤判為待補齊。

## 1.1 已確認答案（agy PLANCHECK，Claude 核實後回寫）

- **Q1 → 修法 (a)**：讓 `is_answer_thin` 辨識佔位常數。常數改定義於 `src/pageindex/answer_generator.py`
  （命名 `GAP_PLACEHOLDER_ANSWER`），由 `src/batch/gap_checker.py` 匯入作為 `_DEFAULT_PLACEHOLDER_ANSWER`，
  維持 `pageindex` 不反向依賴 `batch` 的分層方向。agy 實測兩模組互相 import 無循環。
  消費端無須個別修改：三處（`batch_answer_job.py:57`、`faq_review.py:112`、`answer_generator.py:225`）
  皆透過呼叫 `is_answer_thin` 自動生效。
- **Q2 → 不需要資料庫回填**。既有 200 筆的 `answer` 本身即為該常數，修法 (a) 生效後 `is_answer_thin` 直接回 True。
  **Claude 核實（2026-12-17）**：唯讀查詢 200 筆 pending，`answer` **完全等於**佔位常數者 **200/200**，
  長度分布僅 `[52]`，無空白或變體。故精確字串比對可涵蓋全部，不需改寫任何醫療內容列。
- **Q3 → 不會誤判覆蓋保護**。`is_answer_thin` 僅對 `answer.strip() == GAP_PLACEHOLDER_ANSWER` 回 True，
  其他 ≥30 字的實質內容仍回 False，`generate_answer_for_faq:225` 的保護不受影響。

**實作補充要求（Claude）**

- 比對一律以 `(answer or "").strip() == GAP_PLACEHOLDER_ANSWER` 精確比對，**不得**改用「包含」或模糊比對，
  以免誤判引用了該句的真實內容。
- 不得調整 `THIN_ANSWER_CHARS`。

## 2. 任務（待 Q1–Q3 定稿）

### T1 重現測試（先行，必須先紅）

- 斷言：以 gap 的佔位答案呼叫 `is_answer_thin(question, placeholder)` 應為 True（目前為 False）。
- 斷言：臨時 DB 中寫入佔位列後，`get_pending_unanswered_ids()` 應挑中它（目前為 0 筆）。
- 修正前必須先失敗，SUMMARY 須貼紅燈輸出。

### T2 修正判斷

- 依 Q1 結論實作，並確認三個消費端（批次 autofill、Web「待補齊」旗標、生成端覆蓋保護）行為一致。

### T3 既有 200 筆的處置

- 依 Q2 結論。若需回填，**只寫出方案與腳本，不得執行**；執行與否由 Claude 徵得使用者同意。

## 3. 測試與驗收

- 新測試：`.venv/bin/python -m pytest tests/<新檔> -q -p no:cacheprovider`
- 相關既有：`REVIEW_PHYSICIAN=測試醫師 .venv/bin/python -m pytest tests/test_batch*.py tests/test_gap*.py tests/test_faq*.py tests/test_answer*.py -q -p no:cacheprovider`
- 回歸：`REVIEW_PHYSICIAN=測試醫師 .venv/bin/python -m pytest tests/ -q -p no:cacheprovider --continue-on-collection-errors`
- **基準比對規定**：須在修正前的 commit 自行取得全套基準並逐項比對，列出新增與修復。
  不得以「皆為既有失敗」一語帶過（Phase 74 第二輪曾因此誤報）。
- 驗收由 Claude 以隔離 worktree 複核並產出 `75-UAT.md`。

## 4. 執行限制

- **不得寫入正式 `clinic.db`**；一律臨時 DB 或副本。
- **不得改寫、核准或刪除既有 200 筆 pending 的任何欄位**（醫療內容，需使用者授權）。
- 不得放寬 `max_pending`、不得關閉 `funnel_alert`、不得改 `faq_review.py` 的 `REVIEW_PHYSICIAN` 防護。
- 不得為了讓測試通過而降低 `THIN_ANSWER_CHARS`（那會讓真正過短的答案被視為完整）。
- 不得 push、不得 merge；每修一項就 commit。
- 真值與黃金集唯讀（CLAUDE.md §1）。

## 5. 不在範圍

- `max_pending` 上限值本身的調整。
- Phase 74 已完成的 gap→plan_faq 資料流。
- 2026-12-16 `skip_faq: true` 的來源調查。
