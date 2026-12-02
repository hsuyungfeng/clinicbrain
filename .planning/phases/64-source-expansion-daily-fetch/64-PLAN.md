# 64-PLAN：來源擴充與每日抓取排程（白名單審核、每日配額、背壓）

> 作者：Claude（Planner）｜日期：2026-12-01｜狀態：草案，待 agy PLANCHECK
> 專案：`./clinicbrain`｜角色：agy＝planchecker + executor；Hermes＝tester（UAT）。Claude 不得自行標記 PASS。
> 前置：Phase 58–63 已完成（接地管線、安全閘門、候選隔離、入庫流程）。

## 0. 已確認的事實（Claude 唯讀查證）

- 白名單 `data/icd10/source_allowlist.json`：目前 3 個來源（medlineplus.gov、www.nhs.uk、health99.hpa.gov.tw）；`sp1.hso.mohw.gov.tw`（台灣 e 院）已因 WAF 排除。
- ICD-10 主題目錄 `data/icd10/primary_care_36_catalog.json`：36 個基層主題。
- URL 對照 `data/icd10/source_url_map.json`：人工維護，部分來源為 null。
- Phase 62：母體 391 支、接地 215 支（候選，`applied=false`），另 176 支由負責人簽核略過。215 支目前**等待醫師預審**，尚未入庫。
- 醫師每日可審核量：**約 30 支候選**（使用者提供）。以此估算，215 支積壓約需 **7–8 個工作日**清空。
- 抓取成本可忽略（本地 Firecrawl 免費；若用 DeepSeek fetch 約 5 元/1,000 次）。瓶頸是預審，不是抓取。

## 1. 範圍

| 任務 | 內容 |
|------|------|
| T1 白名單審核流程 | 新增來源或新路徑前必須經過審核：robots.txt、授權條款（須為公共領域或明確允許再利用）、語言、署名要求、crawl delay。白名單項目新增 `review_status`（`pending` / `approved` / `rejected`），**只有 `approved` 才能被抓取**。審核結果由人工寫入，程式不得自動核准。 |
| T2 每日配額 | 新增設定 `DAILY_FETCH_CAP`，預設 **30**（與醫師每日審核量一致）。每日抓取量 = min(DAILY_FETCH_CAP, 可用額度)。 |
| T3 背壓（backpressure） | 抓取前讀取「待預審候選數」（`_nhi_edu_candidates` 中 `review_status` 為 pending 的數量）。若待預審數 ≥ **30**（一天的審核量），當日抓取量為 **0**，並記錄原因。待預審數降到 30 以下才恢復。 |
| T4 排程（僅產出，不啟用） | 提供每日抓取的入口腳本與 dry-run 模式；**不修改任何排程設定**，不啟用 cron／scheduler。啟用需使用者另行授權。 |
| T5 測試 | 以 mock 測試：白名單狀態過濾、配額上限、背壓閾值（29／30／31 三個邊界）、dry-run 不發出網路請求。 |

## 2. 硬性禁止

1. 不得呼叫真實外部網站（測試與 dry-run 全部使用 mock 或離線資料）。
2. 不得修改 `golden/`、`nhi400_manifest`、`nhi200_v2_manifest` 或任何真值檔案（需保持 SHA-256 不變）。
3. 不得寫入 `clinic.db`、`rag.db`，不得入庫 `edu_json`。
4. 不得啟用或修改任何排程（cron、scheduler、Prefect deployment）。
5. 不得自動把 `review_status` 改為 `approved`。
6. 不得 commit 或 push；工作區其他未提交改動一律不碰。

## 3. 允許修改的檔案

- `data/icd10/source_allowlist.json`（僅新增 `review_status` 欄位，既有 3 個來源預設為 `approved`，並註記審核日期）
- 新增 `src/...` 或 `scripts/...` 的抓取配額與背壓模組（路徑由 PRECHECK 決定）
- 新增測試檔（`tests/`）
- 本 phase 目錄下的產出檔

## 4. 驗收條件（Hermes UAT 依據）

| ID | 條件 | 證據 |
|----|------|------|
| A1 | 白名單中 `review_status != approved` 的來源，抓取函式拒絕並回傳明確錯誤 | 測試輸出 |
| A2 | `DAILY_FETCH_CAP` 預設為 30；當日抓取量不超過 cap | 測試輸出 |
| A3 | 背壓邊界：待預審 29 → 可抓；30 → 抓取量 0；31 → 抓取量 0 | 測試輸出 |
| A4 | dry-run 不發出任何網路請求（以 mock 驗證呼叫次數為 0） | 測試輸出 |
| A5 | 真值檔 SHA-256 與執行前相同；`clinic.db` 未被修改 | `sha256sum` 與資料庫唯讀查詢 |
| A6 | 排程設定（cron、scheduler、Prefect）未被修改 | `git diff --stat` 與設定檔比對 |
| A7 | pytest 與 py_compile 通過 | 指令輸出 |

## 5. 風險與待決事項

- R1：待預審數以檔案數或狀態欄位計算，需在 PRECHECK 確認兩者的口徑一致，避免重複計算。
- R2：醫師實際產能可能隨週次波動；30 是估計值，應保留可調參數，並在 UAT 後回報實際使用情況。
- R3：MedlinePlus、NHS 為英文來源，翻譯與本地化仍需 LLM 與人工審核，本 phase 不改變這個流程。
- D1（待使用者決定）：每日排程何時啟用，以及是否允許自動抓取到候選階段（本計畫只到 dry-run 為止）。

## 6. 角色與流程

- **agy（planchecker）**：審查本計畫並做 PRECHECK（唯讀），產出 `64-PLANCHECK.md` 與 `64-PRECHECK.md`。
- **agy（executor）**：PLANCHECK PASS 後依 §3 實作與測試，產出 `64-SUMMARY.md`。
- **Hermes（tester）**：依 §4 獨立驗收，產出 `64-UAT.md`，完成後送出 `/new`。
- **Claude**：核實證據，整合回報；commit 與啟用排程需使用者授權。
