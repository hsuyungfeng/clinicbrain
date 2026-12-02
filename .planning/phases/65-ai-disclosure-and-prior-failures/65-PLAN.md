# Phase 65 PLAN：AI 助理揭露（首次互動）與既有測試失敗調查

- 規劃者：Claude（Planner & Coordinator）
- 日期：2026-12-02
- 狀態：待 agy PLANCHECK（Claude 不得自行標記 PASS）
- 依據：`docs/gap-analysis-marketing-automation-blueprint.md` 第 0 節決策紀錄

## 1. 目標

- **A. AI 身分揭露（P0-a）**：只在工作階段首次互動時回傳 `ai_disclosure`，之後不再附帶。
- **B. 既有測試失敗調查**：查明並分類失敗原因；不得在未經使用者決定前修改 prod 基準或正式資料庫。
- **C. 全量回歸比對**：證明 A 的改動未新增失敗。

非目標（使用者已決定）：P0-b 紅旗升級通知、P0-c 防竄改稽核、旁白音軌（IR narration）、留資與對話同意（交由 doctor-toolbox.com）。

## 2. 已完成的改動（A，程式已寫、尚未 commit）

| 檔案 | 改動 |
|---|---|
| `src/general/disclaimer.py` | 新增 `AI_DISCLOSURE_TEXT`；`DISCLAIMER_TEXT` / `RED_FLAG_DISCLAIMER_TEXT` 已還原為原文（揭露不混入法定免責） |
| `src/api/models/general.py` | `GeneralQueryRequest.ai_disclosure_shown: bool = False`；`GeneralConsultResponse.ai_disclosure: Optional[str] = None` |
| `src/api/routes/general.py` | `/general/query`、`/general/consult`、`/general/consult/jobs` 在 `ai_disclosure_shown=False` 時附 `ai_disclosure` |
| `src/general/consult_jobs.py` | `submit_job(..., include_ai_disclosure=True)`；紅旗、busy、worker 正常與例外路徑皆經 `_attach_ai_disclosure()` |
| `src/web/static/consult.js` | 送出時帶 `ai_disclosure_shown`（sessionStorage 旗標）；收到 `ai_disclosure` 時顯示並寫入旗標 |
| `tests/test_ai_disclosure.py` | 新增 9 項測試（常數分離、非真人文字、無價格數字，以及 `/general/query`、`/general/consult`、`/general/consult/jobs` 三個端點的首次/後續行為） |

設計理由：諮詢端點刻意設計為匿名且無狀態（`routes/general.py` 文件註明「不記錄提問歷史」），伺服器無法判斷「首次」，故由用戶端旗標決定；伺服器預設為回傳（保守方向）。

## 3. 已知既有失敗（B）— 調查結論

全量 HEAD 基準執行：**65 failed、3 errors、2118 passed**（`.scratch/baseline_full.txt`，`git checkout HEAD` 還原我的改動後執行）。

| 類別 | 測試 | 根因（已驗證） | 性質 |
|---|---|---|---|
| 1. prod 雜湊守衛 | `test_phase12_acceptance.py`（5 項）、`test_phase22_e2e_acceptance.py::test_db_sha256_unmodified`、`test_real_llm_batch.py`（3 項 ERROR） | 守衛比對 `clinic.db` 與 `prod.sha256`。基準 `5fb8328d`（commit c761da5）≠ HEAD 的 `clinic.db`（`4fa11822`）≠ 工作區（`2267ae21`）。工作區多出 faq_cache +44、web_research_cache +10、knowledge_refresh_log +3，皆為排程 pipeline 實際寫入（非測試污染；測試未改動 mtime） | **需使用者決策**：更新基準（需人工簽章）或改寫守衛為「測試前後快照比對」。不得由代理人自行更新 `prod.sha256` |
| 2. 診所 FAQ 短路 | `test_query_disclaimer_field.py`（2 項） | commit e8ba0d6（2026-11-17，`generalize_all_knowledge.py`）已將全部 FAQ `clinic_id` 設為 NULL（HEAD：clinic_upload 94、llm_generated 574、web_upload 909，診所專屬列為 0）。測試仍預期 `data_level == 'clinic'` | **需使用者決策**：測試期望過時（改為 general），或還原診所專屬資料 |
| 3. 其他 | 見 `.scratch/baseline_full.txt` 完整清單 | 尚未逐一分類 | 本階段 PRECHECK 需分類 |

## 4. 工作項目

### W1（A）實作驗證
1. 跑 `tests/test_ai_disclosure.py`、`test_general_disclaimer.py`、`test_general_consult.py`、`test_api_general.py`、`test_reel_script.py`、`test_patient_compose.py`，預期全綠。
2. `node --check src/web/static/consult.js`。
3. 以瀏覽器或 API 實測：同一 sessionStorage 下第二次送出不再出現揭露（如可行；否則標註未驗證）。

### W2（C）全量回歸比對
1. 本次工作區全量執行（`.scratch/mine_full.txt`）與 HEAD 基準（`.scratch/baseline_full.txt`）以「失敗節點 ID 集合」比對。
2. 判定：`only_with_change` 必須為空；若非空，逐項調查。
3. 注意：先前一次比對因輸出截斷而不可靠，本次須以 `-rfE` 完整清單為準。

### W3（B）分類與報告
1. 逐一分類 HEAD 基準的 65 失敗 + 3 錯誤，歸入：prod 守衛 / 資料期望過時 / 環境（缺 tesseract、playwright 等）/ 其他。
2. 不得修改 `prod.sha256`、`clinic.db`、`golden/`、`blind/`。

## 5. 驗收條件

- [ ] A：上述測試全綠；揭露僅於 `ai_disclosure_shown=False` 時出現。
- [ ] C：`only_with_change` 集合為空。
- [ ] B：每一項既有失敗都有分類與證據路徑；兩項需決策者已清楚列出。
- [ ] 未 commit、未改正式資料庫、未改基準雜湊。

## 6. 角色與派工

| 代理 | 任務 | 產出 |
|---|---|---|
| agy（planchecker） | 審查本計畫、PRECHECK（環境、port、測試入口、守衛機制） | `65-PLANCHECK.md`、`65-PRECHECK.md` |
| agy（executor） | 僅在 PLANCHECK 為 PASS 後執行 W1、W2、W3 的唯讀部分與分類整理 | `65-SUMMARY.md` |
| hermes（tester + discuss） | 依使用者指示參與討論（可測性、邊界風險）；執行完成後獨立驗收 | `65-DISCUSS-hermes.md`、`65-UAT.md` |
| Claude（planner） | 計畫、收斂、結案、向使用者回報 | `HANDOFF.json` 或結案摘要 |

注意：`CLAUDE.md` §4.1 原定 Hermes 不參與預檢與討論。本次依使用者明確指示讓 Hermes 參與討論；Hermes 仍不得修改程式。

## 7. 待使用者決策（不由代理人決定）

1. prod 守衛：更新 `prod.sha256` 基準（需人工確認 2026-12-02 的寫入來源與簽章），或改寫為快照比對？
2. 診所 FAQ 短路測試：改為期望 `general`，或還原診所專屬資料？

## 8. 回報規則

- 每位代理完成、失敗或阻斷時，先寫入產出檔，再以 `herdr agent prompt` 回報 Claude（pane `wB:p1`）。
- 產出檔為正式回報管道。
