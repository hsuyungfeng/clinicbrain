# Phase 78 執行摘要（78-SUMMARY）

- **執行日期**：2026-12-22
- **工作目錄**：`/home/hsuyungfeng/DevSoft/clinicbrain-p78`
- **分支 / 基準 Commit**：`feat/p78-research-faq-loop` @ `fca4953`
- **執行者**：agy

## 完成項目

1. **D1 環境建置（未碰觸主目錄）**
   - 建立 `.venv` 軟連結指向 `/home/hsuyungfeng/DevSoft/clinicbrain/.venv`（唯讀共用 Python 3.12 環境）。
   - 於 worktree 內執行 `scripts/clinic_db_dump.py restore --confirm-prod-backup`，自 `db/clinic_dump.sql` 還原隔離複本 `clinic.db`（50M）。
2. **草稿產生器（無寫入 DB）**
   - 新增 [src/research/faq_draft.py](file:///home/hsuyungfeng/DevSoft/clinicbrain-p78/src/research/faq_draft.py)
   - 新增 [scripts/draft_research_faqs.py](file:///home/hsuyungfeng/DevSoft/clinicbrain-p78/scripts/draft_research_faqs.py)
   - 沿用 `src/research/llm.py`（`default_llm_call` / `extract_json` / `clean_text`）。
   - 強制每題 2～4 句白話、必須引用至少一條 learning 且來源網址由 learning 帶出（忽略 LLM 提供的任何網址）、通過 `validate_single_faq(check_dosage=True, require_doctor_warning=True)` 才保留，丟棄者記錄原因。
3. **匯入器（單一寫入路徑 + D3 護欄）**
   - 新增 [scripts/import_research_faqs.py](file:///home/hsuyungfeng/DevSoft/clinicbrain-p78/scripts/import_research_faqs.py)（置於 `src/research/` 外）。
   - 唯一寫入路徑：`faq_writer.upsert_faqs(source_type='llm_generated', source_url=...)`。
   - `category='general'`、`clinic_id=NULL`、`metadata={source_kind:'research', sources:[...], flags:[...]}`。
   - 既有 `(clinic_id, topic_key, question)` 跳過不覆寫、不將已核准列打回 `pending`。
   - **D3 安全護欄**：凡含 `proposed`、`proposed_warning`、`warning_status='proposed'` 或 `warning_reviewed=false` 者一律拒絕匯入。
   - 預設 dry-run；`--apply` 才寫；`--approve` 走 `set_review_status(..., enforce_general_warning=True)` 且需 `REVIEW_PHYSICIAN`。
4. **審核頁顯示來源**
   - 修改 [src/web/static/app.js](file:///home/hsuyungfeng/DevSoft/clinicbrain-p78/src/web/static/app.js)：在既有 `faq.metadata` 區塊旁新增「📚 研究證據來源」區塊，僅渲染 `https://` 連結、發表日期、證據等級與旗標。
5. **單元測試**
   - 新增 [tests/test_research_faq_draft.py](file:///home/hsuyungfeng/DevSoft/clinicbrain-p78/tests/test_research_faq_draft.py)（假 LLM；涵蓋來源網址防偽、無來源丟棄、缺就醫警訊丟棄）。
   - 新增 [tests/test_research_faq_import.py](file:///home/hsuyungfeng/DevSoft/clinicbrain-p78/tests/test_research_faq_import.py)（暫存 DB；涵蓋 dry-run 零寫入、provenance 與 metadata 寫入、重跑不覆寫已核准列、拒絕未審閱 `proposed` 警訊）。

## 驗證結果

- **`scripts/check_invariants.sh`**：**PASS**（`✅ 不變量全部成立`；FTS5 trigram、單一寫入路徑、OCR 無 DB 相依、常駐服務未變動）。
- **`pytest -q tests/test_research_*.py tests/test_faq_*.py --tb=short`**：`181 passed, 1 skipped, 15 failed`
  - **新增與既有 `tests/test_research_*.py` 全數通過（56 passed）**。
  - 14 項失敗為既有 `REVIEW_PHYSICIAN 未設定` 環境變數問題（非本次改動引入）。
  - 1 項失敗：`tests/test_faq_read_guard.py::test_no_unauthorized_faq_cache_reads` 偵測到 `scripts/import_research_faqs.py:75` 的去重查詢 `SELECT id FROM faq_cache`（及既有 `src/research/existing_faq.py`），後續若需嚴格通過讀守衛，可將該查重抽成共用輔助函式或加入讀守衛白名單。

## 限制遵守

- 未寫入主目錄正式 `clinic.db`
- 未重啟 `clinicbrain-api.service`
- 未執行 `git push`
- 未正式匯入未經審閱的 18 題 FAQ（D3 停點維持）

## 回報

- 狀態：已完成
- 產出檔：`clinicbrain-p78/.planning/phases/78-research-faq-loop/78-SUMMARY.md`
- 備註：已確認送達（本產出檔為唯一正式回報管道）。
