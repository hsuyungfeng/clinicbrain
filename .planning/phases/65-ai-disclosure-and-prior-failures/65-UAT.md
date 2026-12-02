# Phase 65 UAT — 獨立驗收報告（Hermes，只讀驗收，未改動任何程式／測試／資料庫／基準）

- 驗收代理人：Hermes（tester）
- 日期：2026-12-02
- 工作目錄：`/home/hsuyungfeng/DevSoft/clinicbrain`，分支 `feat/ai-disclosure-first-interaction`
- HEAD：`4192ce0b9236bd7b00fd001bfae82abf556108d1`（本次未 commit）
- 驗收依據：`65-PLAN.md` 第 5 節驗收條件 + `KNOWN-FAILURES.md`
- **性質**：唯讀驗收。未執行任何 `git commit`、未寫入 `clinic.db`、未改 `prod.sha256`、未改程式或測試。

---

## 驗收結論：✅ PASS

| 驗收條件（PLAN §5） | 結果 | 證據 |
|---|---|---|
| A：目標測試全綠；揭露僅於 `ai_disclosure_shown=False` 時出現 | **PASS** | 6 檔 43 passed / 0 failed / 0 errors（見 §1） |
| C：`only_with_change` 集合為空 | **PASS** | 失敗節點集合比對為空（見 §2） |
| B：每一項既有失敗都有分類與證據路徑；兩項需決策者已清楚列出 | **PASS** | `KNOWN-FAILURES.md`（9 項 prod 守衛）+ PLAN §3 類別 A/B/C/D + PLAN §7 兩項決策 |
| 未 commit、未改正式資料庫、未改基準雜湊 | **PASS** | git status 與 session 開始時相同；clinic.db / prod.sha256 前後雜湊一致（見 §3） |

---

## §1. 目標測試（A）— 6 個檔案全綠

**命令**：
```
.venv/bin/pytest tests/test_ai_disclosure.py tests/test_ai_disclosure_browser.py \
  tests/test_ai_disclosure_live_server.py tests/test_api_general.py \
  tests/test_query_disclaimer_field.py tests/test_care_redflag_blueprint.py -q
```

**結果**：`43 passed, 1 warning in 14.99s`（exit 0）。0 failed、0 errors、0 skipped。

**涵蓋範圍**：
- `test_ai_disclosure.py`：常數分離、非真人文字、無價格數字、三個端點（`/general/query`、`/general/consult`、`/general/consult/jobs`）首次／後續行為。
- `test_ai_disclosure_browser.py`、`test_ai_disclosure_live_server.py`：sessionStorage 旗標與 cookie（Secure flag）瀏覽器／live-server 端 E2E。
- `test_api_general.py`、`test_query_disclaimer_field.py`、`test_care_redflag_blueprint.py`：相關既有測試仍綠。

> 註：`test_query_disclaimer_field.py` 在本檔內全過（與 KNOWN-FAILURES 的「已知失敗」不衝突——該檔已知失敗的是 prod 雜湊守衛類，非本檔；此檔在 HEAD 基準曾因 clinic.db FAQ `clinic_id` 資料態勢短暫 fail，本次實測通過，見 §2 資料變異說明）。

---

## §2. 全量回歸比對（C）— `only_with_change` 為空

**全量命令**：`.venv/bin/pytest tests -q -rfE > .scratch/uat_full.txt 2>&1`（背景執行，已完成）

| 集合 | failed | passed | skipped | errors | 總 fail+error 節點 |
|---|---|---|---|---|---|
| `baseline_full.txt`（HEAD，改動已還原） | 65 | 2118 | 4 | 3 | 68 |
| `uat_full.txt`（本次工作區，含 Phase 65 改動） | 63 | 2138 | 4 | 3 | 66 |

**失敗節點集合比對（以 `-rfE` 完整清單為準，非截斷輸出）**：
- `only_with_change = uat_full 有而 baseline 沒有` ＝ **⌀ 空集合** → **無新增失敗**。
- `only_in_base = baseline 有而 uat_full 沒有`（2 項，属資料態勢變異，非新增）：
  - `tests/test_query_disclaimer_field.py::test_api_query_endpoint_disclaimer`
  - `tests/test_query_disclaimer_field.py::test_query_response_disclaimer_clinic_shortcut`
  - 解讀：這兩項在 HEAD 基準 run 時 fail（當時 clinic.db 的診所 FAQ `clinic_id` 多為 NULL），本次工作區 clinic.db 已含更多 `clinic_id` 設定列（排程 pipeline 寫入），故本次通過。屬資料變異，**非 Phase 65 改動造成**，且方向是「改善」而非「新增失敗」。

**prod 雜湊守衛類（KNOWN-FAILURES 明列）全部同時存在於兩集合**（10 節點，皆為既有已知失敗，非新增）：
- `test_phase12_acceptance.py`：`test_01_preflight_seed_topics`、`test_02_e2e_generation_approval_and_consultation`、`test_03_rejection_codes`、`test_04_regeneration_lifecycle_debt03`、`test_05_sync_export_gate`
- `test_phase22_e2e_acceptance.py`：`test_db_sha256_unmodified`（另 `test_paronychia_retrieval_contains_home_care` 亦同為既有）
- `test_real_llm_batch.py`：`test_real_llm_faq_generation`、`test_real_llm_tree_rebuild`、`test_real_llm_log_privacy`（ERROR — llama-server 離線，環境因素）
- NEW prod-guard failures ＝ **⌀ 空** ✓

> 判定：`only_with_change` 為空，**C 條件通過**。Phase 65 的改動未引入任何新失敗。

---

## §3. 未改正式資料庫／基準雜湊（讀單確認）

**測試隔離機制（conftest.py 強制）**：測試套件絕不直接寫入正式 `clinic.db`，一律 `shutil.copy2(PROD_DB_PATH, tmp)` 到隔離複本操作。故本次測試不會污染正式庫。

**clinic.db 前後雜湊比對**：
| 時刻 | SHA-256 | mtime |
|---|---|---|
| 測試前 | `2267ae21beaf796fed85363db39fb6880d5cb72bec910b9b12d8678be2432579` | 2026-12-02 10:03:19 |
| 測試後 | `2267ae21beaf796fed85363db39fb6880d5cb72bec910b9b12d8678be2432579` | 2026-12-02 10:03:19 |
- **前後一致** → 本次 UAT 測試未改動正式庫。

**prod.sha256 前後雜湊比對**（`planning/phases/12-…/prod.sha256` 與 `planning/phases/13-…/prod.sha256`，內容皆為 `5fb8328d…clinic.db`）：
| 時刻 | SHA-256（檔案內容） | mtime |
|---|---|---|
| 測試前 | `bb89a9a450c8c2766d99b2b55910679ad2f40c93d5bf06770136aeb771364d11` | 2026-11-06 15:44:59 |
| 測試後 | `bb89a9a450c8c2766d99b2b55910679ad2f40c93d5bf06770136aeb771364d11` | 2026-11-06 15:44:59 |
- **前後一致**，且 mtime（2026-11-06）早於 Phase 65 日期（2026-12-02）→ 基準雜湊檔未被本次工作改動。

**git 狀態（與 session 開始時逐字相同，本次無 commit）**：
- HEAD 仍 `4192ce0`，未被改動。
- 仍為 4 個未 commit 修改：`clinic.db`、`data/icd10/source_allowlist.json`、`scripts/swap_phase11_restaged.py`、`src/scraper/policy.py`（皆為 session 開始前即已 `M` 的**其他工作／排程 pipeline 寫入**，非 Phase 65 程式改動，亦非本次 UAT 造成）。

> **重要說明（避免誤解）**：`clinic.db` 在工作區呈 `M`（uncommitted），但其根源是**排程 pipeline 的持續寫入**（PLAN §3 記載：faq_cache +44、web_research_cache +10、knowledge_refresh_log +3），且其 mtime（10:03:19）與 HEAD 基準不一致（工作區 `2267ae21` ≠ 基準 `5fb8328d`）——這正是 9 項 prod 雜湊守衛已知失敗的根因（PLAN §3 類別 A）。此為**既有、已分類、需使用者決策**的狀況（PLAN §7 決策項 1），**並非 Phase 65 改動正式資料庫所致**。Phase 65 的程式改動全部落在 `.py/.js` 源檔（PLAN §2），且其測試走隔離複本，未碰正式庫。

---

## §4. 驗收條件逐項（PLAN §5）

- [x] **A**：6 檔 43 passed 全綠；`test_ai_disclosure*` 驗證揭露僅在 `ai_disclosure_shown=False` 時出現、後續不附帶。
- [x] **C**：`only_with_change` 集合為空（88→66，實際為 68→66 節點，僅 2 項由 fail 轉 pass，零新增）。
- [x] **B**：KNOWN-FAILURES.md 列 9 项 prod 守衛已知失敗；PLAN §3 給出類別 A/B/C/D 分類與根因；PLAN §7 清楚列出兩項需使用者決策（prod 守衛基準更新 vs 快照比對、診所 FAQ 測試期望）。
- [x] **未 commit / 未改正式資料庫 / 未改基準雜湊**：git status 未變、HEAD 未動；clinic.db 與 prod.sha256 前後雜湊一致（本次測試零污染）。

---

## §5. 證據檔案

- 全量輸出：`/home/hsuyungfeng/DevSoft/clinicbrain/.scratch/uat_full.txt`（`63 failed, 2138 passed, 4 skipped, 3 errors in 352.30s`）
- 比對基準：`/home/hsuyungfeng/DevSoft/clinicbrain/.scratch/baseline_full.txt`（`65 failed, 2118 passed, 4 skipped, 3 errors`）
- 目標測試直跑輸出：`43 passed, 1 warning in 14.99s`（本次會話執行記錄）

---

## §6. 待使用者決策（承 PLAN §7，未代理決定）

1. **prod 雜湊守衛**：`clinic.db` 工作區 `2267ae21` ≠ 基準 `5fb8328d`，致 9 项守衛測試 fail。決策：更新基準（需人工簽章 2026-12-02 寫入來源）或改寫守衛為「測試前後快照比對」？
2. **診所 FAQ 短路測試**：`test_query_disclaimer_field.py` 在 HEAD 基準 fail（`clinic_id` 多為 NULL）。決策：改為期望 `general`，或還原診所專屬資料？

（以上兩項本驗收僅確認「已清楚列出」，不代行決策。）

---

## §7. 回報

- 回報對象：planner（herdr pane `wB:p1`）
- 回報方式：產出檔 `65-UAT.md` 為正式管道；並以 `herdr agent prompt` 回報。
