# Phase 78：證據包 → 白話 FAQ → 審核入庫（最小閉環，herdr-team 執行）

## Context

第一階段（PR #4 已合併，`fca4953`）只產出唯讀證據包，FAQ 還要人工整理，也沒有進資料庫。
這次打通一條手動觸發的路：證據包 → 白話 FAQ 草稿 → 以 `pending` 寫入 `faq_cache` 並記來源 → 審核頁看得到來源；
同時把您定稿的 18 題匯入為 `approved`。

```
要成立什麼：一個指令產生帶來源的白話草稿、一個指令入庫待審；18 題上線且可追溯來源
不能碰什麼：夜間批次與排程、golden/blind、既有 FAQ 列、db/clinic_dump.sql 與 prefect.yaml 的未提交修改；
            未經您看過的就醫警訊不入庫；服務重啟、push／PR／合併要您點頭
怎麼驗收：  測試全過；DB 複本跑一題 → pending 且 100% 有來源網址；審核頁看得到來源且您覺得好懂；
            18 題 approved、18 筆來源紀錄、其他列不變
```

不做（留後續 phase）：夜間 research 階段、修改差異紀錄、新知巡檢改接、`research_runs/learnings` 新表
（來源放 `faq_cache.metadata` 與既有 `faq_provenance` 即可）。退件理由必填已存在。

## 工作項目

1. **草稿產生器**（無寫入）：`src/research/faq_draft.py`＋`scripts/draft_research_faqs.py`
   - 輸入證據包 JSON，沿用 `src/research/llm.py`；輸出 JSON＋Markdown。
   - 每題 2～4 句白話；必須引用至少一條 learning，來源網址由 learning 帶出（不由 LLM 產生）。
   - 通過 `validate_single_faq(check_dosage=True, require_doctor_warning=True)`（`src/ingestion/generate_faq.py`）才保留，丟棄的要列原因。
2. **匯入器**：`scripts/import_research_faqs.py`（放 `src/research/` 外，該目錄有「禁止寫入」測試）
   - 唯一寫入路徑 `faq_writer.upsert_faqs(source_type='llm_generated', source_url=…)`。
   - `category='general'`、`clinic_id=NULL`；`metadata={source_kind:'research', sources:[網址/標題/日期/證據等級], flags}`。
   - 同 `(clinic_id, topic_key, question)` 已存在就跳過，避免覆寫或把已核准列打回。
   - 預設 dry-run；`--apply` 才寫；`--approve` 走 `set_review_status(..., enforce_general_warning=True)`，需 `REVIEW_PHYSICIAN`。
3. **審核頁顯示來源**：`src/web/static/app.js`（FAQ 卡片既有 `faq.metadata` 區塊旁）：來源連結（僅 https）、發表日期、證據等級、旗標。
4. **18 題資料檔**：`data/research/phase1_faqs.json`
   - 由定稿 Markdown 轉出；依條號從四份核可證據包 `.md` 取來源網址（條號是分類後順序，不能用 JSON 順序）。
   - topic_key：`icd-m179-knee-osteoarthritis`、`icd-m109-gout`、`icd-j45909-asthma`；粉瘤用新的 `icd-l720-epidermal-cyst`（不沿用 `doc-Lipoma`）。
   - 17 題各補一句該病症的就醫警訊。**停點：您看過警訊文字才匯入。**

## herdr-team 分工（`.planning/phases/78-research-faq-loop/`）

| 步驟 | 誰 | 產出 |
|---|---|---|
| 規劃 | Claude | `78-PLAN.md` |
| 審查＋預檢（API 指向 DB 複本的方式、Port、測試基準） | agy | `78-PLANCHECK.md`、`78-PRECHECK.md` |
| 執行（PLANCHECK 由 agy 標 PASS 後） | agy | 程式、`78-SUMMARY.md` |
| 測試（精簡派工，只給指令與產出路徑） | Hermes | `78-TEST.md` |
| 驗收、18 題正式匯入 | Claude | `78-UAT.md` |

- 用 `../scripts/herdr-team-up.sh` 確認代理；派工後以 `herdr agent get` 確認送達。
- 開發在獨立 worktree（自 `origin/main`，例如 `../clinicbrain-p78`），使用 `clinic.db` 複本，不動主目錄的未提交修改。
- agy／Hermes 不寫正式庫、不重啟服務。

## 正式匯入與部署

1. 避開 02:30～05:30 夜間批次；先 `sqlite3 clinic.db ".backup …"`。
2. 複本 dry-run → 複本 apply → 正式 apply `--approve`。核准後病人端立即查得到（資料讀 DB，不需重啟）。
3. 審核頁改動要合併、主目錄更新、重啟 `clinicbrain-api` 才生效。主目錄目前停在舊分支且 `db/clinic_dump.sql` 有未提交修改，而 `origin/main` 也改過這個檔：屆時先問您怎麼處理，不自行 stash 或覆蓋。

## 驗證

- 新測試：`tests/test_research_faq_draft.py`、`tests/test_research_faq_import.py`（假 LLM、暫存 DB；含重跑不覆寫、無來源丟棄、警訊缺漏丟棄、dry-run 零寫入）。
- `.venv/bin/python -m pytest -q tests/test_research_*.py tests/test_faq_*.py`，與 `origin/main` 基準比對，新增失敗 0；`scripts/check_invariants.sh` 通過。
- DB 複本跑一題（膝關節）：草稿入庫皆 `pending`、100% 有 `faq_provenance`；起測試服務指向複本，審核頁截圖給您。
- 正式匯入後：`approved` 增加 18、`faq_provenance` 增加 18、其他列的筆數與內容雜湊不變。
- `../scripts/check-handoff.sh clinicbrain/.planning/phases/78-research-faq-loop` 回 0。
