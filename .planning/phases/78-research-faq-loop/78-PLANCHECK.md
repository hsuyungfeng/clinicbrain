# Phase 78 計畫審查（78-PLANCHECK）

- **審查日期**：2026-12-22
- **審查對象**：`.planning/phases/78-research-faq-loop/78-PLAN.md`
- **工作目錄**：`/home/hsuyungfeng/DevSoft/clinicbrain-p78`（`feat/p78-research-faq-loop` @ `fca4953`）
- **審查者**：agy

## 結論

**PASS**（無阻斷項 B#；有 3 項執行前需注意之討論項 D#）

## 阻斷項（B#）

無。

## 討論項（D#）

- **D1（環境前置）**：worktree `/home/hsuyungfeng/DevSoft/clinicbrain-p78` 目前無 `.venv/` 與 `clinic.db`。
  - 計畫驗證指令寫 `.venv/bin/python -m pytest ...`，執行時須改用主目錄 `/home/hsuyungfeng/DevSoft/clinicbrain/.venv/bin/python`。
  - `tests/test_faq_review_migration.py` 在 collection 階段會開啟 worktree 根目錄的 `clinic.db` 計算 SHA-256，缺少時會直接 `FileNotFoundError`。執行該組測試前須先準備 DB 複本（或還原 `db/clinic_dump.sql`）。
- **D2（測試服務 Port）**：`src/api/config.py` 預設 `port` 為 `8000`（依 `notes/local-ports.md` 已被 `TWstock` 佔用），正式 `clinicbrain-api` 使用 `8002`。啟動測試 API 指向 DB 複本時，務必顯式設定 `CLINICBRAIN_DB_PATH`、`--port <非衝突埠>`（如 `8003`）與 `--allow-no-auth`。
- **D3（人工停點）**：第 4 項「18 題資料檔」含 17 題補寫就醫警訊，必須維持計畫所定停點，待使用者看過警訊文字後才可執行正式匯入。

## 介面與紅線核對

| 檢查項目 | 結果 | 依據 |
|---|---|---|
| `src/research/llm.py` | 通過 | 檔案存在，`default_llm_call` 已涵蓋 `GENERATION_LOCK` 與跨行程鎖 |
| `validate_single_faq(check_dosage=True, require_doctor_warning=True)` | 通過 | `src/ingestion/generate_faq.py` 簽章完全吻合 |
| `faq_writer.upsert_faqs` 與 `faq_provenance` | 通過 | `src/pageindex/faq_writer.py` 支援 `source_type='llm_generated'`、`source_url` 與 `metadata` 欄位檢查 |
| `REVIEW_GATED_SOURCES` 審核閘門 | 通過 | `src/pageindex/faq_review.py` 已包含 `'llm_generated'` |
| 單一寫入路徑與禁止寫入邊界 | 通過 | 匯入器規劃置於 `scripts/import_research_faqs.py`（`src/research/` 外），預設 dry-run |
| 不寫正式庫、不重啟服務、不動主目錄未提交修改 | 通過 | 計畫已明確限制 |

## 回報

- 狀態：已完成
- 產出檔：`clinicbrain-p78/.planning/phases/78-research-faq-loop/78-PLANCHECK.md`
- 備註：已確認送達（本產出檔為唯一正式回報管道）。
