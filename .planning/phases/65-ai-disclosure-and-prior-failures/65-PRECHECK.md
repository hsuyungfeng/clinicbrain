# Phase 65 PRECHECK：環境、Port、測試入口與守衛機制實測

- 執行者：agy（planchecker）
- 日期：2026-12-02
- 工作目錄：`/home/hsuyungfeng/DevSoft/clinicbrain`

---

## 1. 實測環境與套件相依

| 項目 | 實測結果 | 備註 |
|---|---|---|
| 專案虛擬環境 | `.venv/bin/python`（Python 3.12.13） | **必須使用 `.venv/bin/pytest`** 執行測試 |
| 系統預設 Python / pytest | `/usr/bin/python3`（Python 3.14.4）、`~/.local/bin/pytest` | 缺少 `fastapi` 等專案相依套件，直接執行 `pytest` 會於 collection 階段報 `ModuleNotFoundError: No module named 'fastapi'` |
| Node.js | `/home/hsuyungfeng/.nvm/versions/node/v24.13.1/bin/node`（v24.13.1） | `node --check src/web/static/consult.js` 正常通過（exit 0） |

---

## 2. Port 對照（`notes/local-ports.md`）

實測 `ss -tlnp` 結果：
- 已佔用埠：`3000`、`4200`、`5001`、`8000`（`clinicbrain`）、`8001`、`8002`、`8052`、`8080`（Local LLM）、`15432`。
- **影響評估**：W1–W3 測試皆透過 FastAPI `TestClient` 於記憶體內執行，不需啟動新的 uvicorn/開發伺服器，與上述已佔用 Port **無衝突**。

---

## 3. 測試入口與基準檔案實測

| 檢查項目 | 指令 / 路徑 | 實測結果 |
|---|---|---|
| JS 語法檢查 | `node --check src/web/static/consult.js` | **PASS**（exit 0） |
| AI 揭露測試 | `.venv/bin/pytest tests/test_ai_disclosure.py -q` | **7 passed**（2.17s） |
| W1 相關回歸測試 | `.venv/bin/pytest tests/test_general_disclaimer.py tests/test_general_consult.py tests/test_api_general.py tests/test_reel_script.py tests/test_patient_compose.py -q` | **58 passed**（6.25s） |
| HEAD 基準輸出檔 | `.scratch/baseline_full.txt` | **存在**（128,742 bytes，2026-12-02 17:58） |

---

## 4. 守衛機制與工作區狀態

- `clinic.db` 目前 SHA256：`2267ae21beaf796fed85363db39fb6880d5cb72bec910b9b12d8678be2432579`（與計畫 §3 描述一致）。
- `prod.sha256` 位置：
  - `.planning/phases/12-general-content-generation/prod.sha256`
  - `.planning/phases/13-real-llm-batch-verification/prod.sha256`
- `git status --short` 顯示工作區除 Phase 65 改動外，尚有未 commit 的檔案（包含 `clinic.db`、`data/icd10/source_allowlist.json`、`scripts/swap_phase11_restaged.py`、`src/scraper/policy.py`、`src/visual/daily_fetch.py`、`tests/test_daily_fetch.py` 等）。
- 本次 PRECHECK 未修改任何程式碼、`clinic.db` 或 `prod.sha256`。

---

## 5. 回報

- 結果：PRECHECK 完成，環境與測試入口皆已實測通過（需使用 `.venv/bin/pytest`）。
- 下一步：依 `65-PLANCHECK.md` 結論回報 planner（pane `wB:p1`）。
