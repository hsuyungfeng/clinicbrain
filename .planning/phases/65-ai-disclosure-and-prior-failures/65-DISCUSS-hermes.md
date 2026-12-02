# Phase 65 DISCUSS：Hermes 討論意見（可測性與邊界風險）

- 角色：Hermes（討論角色；依使用者明確指示參與討論，**不改程式**）
- 日期：2026-12-02
- 讀取對象：`.planning/phases/65-ai-disclosure-and-prior-failures/65-PLAN.md`
- 交叉參考：`65-PLANCHECK.md`、`65-PRECHECK.md`、`tests/test_ai_disclosure.py`、`src/general/disclaimer.py`、`src/api/routes/general.py`、`src/general/consult_jobs.py`、`src/api/models/general.py`、`src/web/static/consult.js`
- 本次**未執行任何程式改動、未改資料庫、未改基準**；以下皆為靜態閱讀與既有輸出的交叉核對。

---

## 0. 摘要（先說重點）

本計畫目標清晰、守則明確（不改 `prod.sha256`/`clinic.db`/`golden/`/`blind/`）、A 的伺服器端實作與測試已通過。**但我發現一個計畫文件與實作不符、且完全無自動測試覆蓋的關鍵缺口**：AI 揭露的「首次互動」判斷，計畫 §2 寫明靠前端 `sessionStorage` 旗標，實際 `consult.js` 卻只用**變數級記憶體旗標**（`var aiDisclosureShown`，每次整頁重新載入即重置），且全程沒有任何測試或瀏覽器 E2E 驗證這個真正影響使用者體驗的機制。此外，PLANCHECK D1 與 PRECHECK 對測試數量/覆蓋的描述與實際不符，需先對齊。以下分「可測性」與「邊界風險」兩類列出，並附給 Claude 的討論問題。

**不構成阻斷**（符合我「討論角色」的定位），但建議 Claude 在收斂前決定如何處理第 1、4 項。

---

## 1. 可測性（Testability）

### T1. ⭐ 前端旗標機制：文件說 `sessionStorage`，實際是記憶體變數，且無任何自動測試驗證（最重要）
- **證據**：`consult.js` 第 19-25 行只用 `var aiDisclosureShown = false` + `markAiDisclosureShown()`（設真），**整份檔案 `grep sessionStorage` = 0 次**。送出時帶入的是 `hasShownAiDisclosure()`（line 765），收到揭露時 `markAiDisclosureShown()`（line 885）。
- **落差**：PLAN §2 對 `consult.js` 的記載是「送出時帶 `ai_disclosure_shown`（**sessionStorage 旗標**）；收到 `ai_disclosure` 時顯示並寫入旗標」。實際是「頁載入級的純旗標」，**不是**會跨 reload 存檔的 sessionStorage。
- **行為差異（實測可推論）**：
  - sessionStorage：同分頁內刷新/跳轉都存活，關閉分頁才重置。
  - 現有記憶體變數：**每次整頁重新載入（F5 或同頁跳轉）都歸零 → 揭露會每次都重現**。
- **無測試覆蓋**：`node --check`（W1.2）只檢查語法，不檢查「收到揭露→設旗標→下次不送旗標」這串實際邏輯。W1.3 想以瀏覽器實測「同一 sessionStorage 下第二次送出不再出現揭露」，但：
  - `TestClient`（單元測試）碰不到 `sessionStorage`/`consult.js`，無法驗證前端行為。
  - 以現有記憶體變數語意，只有在**同一頁載入、不刷新**下連發兩次才「第二次不顯」；若 W1.3 的瀏覽器腳本做了刷新，反而會看到揭露重現——與計畫描述矛盾。
- **建議 Claude 決定**：(a) 更新 PLAN §2 文件使其符合實際（記憶體變數，並說明「每頁載入顯示一次」的語意）；或 (b) 若設計本意是跨刷新存活，則需把 `consult.js` 改成真正寫 `sessionStorage`（這屬改程式，超出本階段唯讀/討論範疇，交由 executor 處理）；或 (c) 補一支 Playwright 瀏覽器 E2E 直接驗證旗標流程，而非僅 `node --check`。無論選哪個，都應在 `65-SUMMARY.md` 明確記錄「前端旗標機制為何、由什麼測試涵蓋」。

### T2. `consult_jobs.py` 的 worker 正常/例外兩個 `_attach_ai_disclosure` 路徑無測試到達
- **證據**：`consult_jobs.py` 內 `_attach_ai_disclosure` 有三個調用點：紅旗同步（line 101）、busy（line 117）、worker 正常結果（line 182）、worker 例外（line 186）。
- **缺口**：`test_ai_disclosure.py` 走 `/api/v1/general/consult/jobs` 端點，但只傳 `RED_FLAG_QUERY = "我胸口好痛"`（`test_ai_disclosure.py:15`），永遠走**紅旗分支**（line 92-101），不建 worker、不呼叫模型。因此 worker 內 **line 182（正常 LLM 結果）與 line 186（例外→no_match）的揭露附加從未執行**。
- **原因**：route `post_general_consult_jobs`（`general.py:142`）不傳入 `patient_llm`/`compose_llm`，測試經端點無法注入 fake LLM。要觸达 worker 路徑需直接呼叫 `submit_job(..., patient_llm=<fake>)` 並傳非紅旗問句——目前沒有任何測試這樣做。
- **風險**：若 worker 正常/例外路徑的揭露附加有 bug（例如 `deep_mask_prices` 把 dict 變結構後漏掉 `ai_disclosure`、或例外路徑忘記 attach），**現有測試完全抓不到**。
- **建議**：補一支直接對 `submit_job` 注入 fake LLM、傳非紅旗問句的測試，驗證 worker 回傳結果（含 no_match 例外路徑）正確帶入 `ai_disclosure`（當 `include_ai_disclosure=True`）。

### T3. 三個端點測試全部只覆蓋「紅旗分支」，`answered`/`no_match` 狀態的揭露路徑未測
- **證據**：`test_ai_disclosure.py` 九個測試全用 `RED_FLAG_QUERY = "我胸口好痛"`。
  - `/query`（line 43-57）走 `consult_general`，但紅旗會先短路，未觸及 FAQ 命中（`answered`）路徑。
  - `/consult`（line 79-93）`patient_consult` 遇紅旗不呼叫模型（測試註解 line 80 明說），未測「已核准資料回答」與「LLM 生成」分支的揭露。
- **風險**：揭露在 `status ∈ {answered, no_match, llm_general}` 時的附加行為（含價格清洗 `deep_mask_prices` 後是否仍保留 `ai_disclosure`）未被驗證。
- **建議**：以非紅旗、且 DB 內可命中 FAQ 的問句，補 `/query` 的 `answered` 首次/後續揭露測試（用隔離庫內既有 general FAQ 或寫入一行可控 FAQ）。

### T4. 測試數量/覆蓋與 PLANCHECK、PRECHECK 的描述不符，收斂前需對齊
- **證據**：`--collect-only -q` 顯示 `test_ai_disclosure.py` 實際 **9 項**，且三端點（`query` / `consult/jobs` / `consult`）的首次與後續皆涵蓋；`.venv/bin/pytest tests/test_ai_disclosure.py -q` 執行結果 **9 passed**。
- **不符點**：PLAN §2 寫「新增 9 項測試」——與實際一致。但 PLANCHECK.md D1 稱「實測該檔實際為 **7 項測試**，僅涵蓋 `query` 與 `consult/jobs`，**未涵蓋 `consult`**」；PRECHECK.md line 32 紀錄「**7 passed**」。兩者都落後於目前檔案狀態（似乎是對較早版本實測所致）。
- **影響**：若 executor/UAT 照 PLANCHECK D1 的錯誤描述去「確認是否補齊 `/general/consult` 測試」，會得到錯誤結論（實際已補齊且通過）。
- **建議**：Claude 在收斂時把 D1 改為「已涵蓋三端點、9 項全綠」，並註記 PRECHECK 的「7 passed」為舊版實測。本檔視 D1 為**已解決的陳舊項目**。

### T5. 揭露文字的价格/禁詞測試只打到常數，沒打到「回應欄位」端對端
- **證據**：`test_disclosure_has_no_price_digits`（line 38-40）只斷言 `AI_DISCLOSURE_TEXT` 常數無數字；`test_disclosure_states_not_human`（line 32-35）只斷言常數含「AI」與「並非真人醫師」。
- **說明**：常數是單一權威來源（`disclaimer.py`），常數通過即來源安全，此設計可接受。但嚴格來說，沒有測試驗證「端點回傳的 `ai_disclosure` 欄位值 == 該常數且無價格/保證療效詞」。因常數本身已固定且被 route 直接引用，風險低。
- **建議**：可選——`test_query_first...` 已斷言 `resp.json()["ai_disclosure"] == AI_DISCLOSURE_TEXT`（line 47），實際已間接涵蓋「欄位 == 常數」。此项基本無欠，僅提示。

---

## 2. 邊界風險（Boundary / Edge Risks）

### B1. 「伺服器預設必回」+「僅靠客戶端旗標」＝合規責任完全落在未驗證的客戶端
- 設計（PLAN §2 末）：`/general/*` 匿名無狀態，伺服器無法判斷「首次」，故**預設回傳揭露**，由客戶端 `ai_disclosure_shown` 決定不附。這是保守方向（偏向繼續告知），安全。
- **邊界風險**：
  - 反向失敗模式：任何客戶端若在真正的「首次互動」就傳 `ai_disclosure_shown=True`（前端 bug、快取共用、或他人機器），伺服器**無法保護**，揭露會被永久省略 → 這正是 P0-a 要防的合規缺口（使用者未在首次得知這是 AI）。
  - 正向邊界：`consult.js` 用記憶體變數 → 使用者每重新載入頁面都會再看到揭露。對合規而言較安全（偏向告知），但產生 UX 重複顯示，且與「sessionStorage 只顯示一次」的設計預期不符（見 T1）。
- **是否阻斷**：否。匿名無狀態是既有設計取捨；此為**已知且偏向安全的邊界**，建議記錄為「接受並文件化」，不必改為有狀態。但建議在 SUMMARY 明確寫出「揭露顯示與否完全由客戶端旗標決定，伺服器不做二次保護」，讓使用者知情。

### B2. W2 全量回歸比對的 `only_with_change` 可能被其他未 commit 改動汙染
- **證據**：PRECHECK.md line 44 列工作區尚有未 commit 檔案（`clinic.db`、`data/icd10/source_allowlist.json`、`scripts/swap_phase11_restaged.py`、`src/scraper/policy.py`、`src/visual/daily_fetch.py`、`tests/test_daily_fetch.py` 等）；PLANCHECK D2 亦提 `policy.py`/`daily_fetch.py`。
- **風險**：W2 用「工作區（mine_full）vs HEAD（baseline_full）」以失敗節點集合比對。若這些**非 Phase 65 的改動**本身改變了某些測試結果，`only_with_change` 會非空，但根因與 AI 揭露無關 → 可能誤判 A 的改動引入失敗，或反之掩蓋真問題。
- **PLAN 現況**：W2.2 只說「若非空，逐項調查」，未給「如何歸因於 disclosure-change vs 既有工作區改動」的程序。
- **建議**：執行 W2 前，先記錄一份「工作區未 commit 檔案清單」，把 `only_with_change` 中的失敗節點逐一標註是否與 Phase 65 改動檔案（disclaimer/routes/consult_jobs/models/consult.js/test_ai_disclosure）相關；只有歸因到 Phase 65 的才算 A 的責任。驗收 C 應建立在「排除既有工作區噪音後」的淨集合上。

### B3. 全量回歸對環境狀態敏感，基線 vs 本次可能產生噪音差異
- **證據**：HEAD 基準「65 failed、3 errors、2118 passed」（PLAN §3）。3 errors 高度可能是 `test_real_llm_batch.py`（需 llama-server，`PRECHECK`/AGENTS 提及其自動檢測 llama-server 離線則跳過）或 playwright/tesseract 缺失的測試。
- **風險**：若 baseline_full.txt 抓取時與 W2 本次執行的環境不同（llama-server 有無、playwright/browser 是否安裝、tesseract 是否裝），`only_with_change` 會混入環境造成的增減，而非程式造成的。PLAN 提到「先前一次比對因輸出截斷而不可靠」，但**未處理環境漂移**這層。
- **建議**：(a) 比對前固定環境（關/開 llama-server、確認 playwright 已裝），讓 baseline 與 mine 同環境；(b) 用 `-rfE` 完整失敗節點清單（PLAN 已要求）並對照分類；(c) 對環境相關的失敗（missing tesseract/playwright/llama-server）先建立白名單/分組，排除出 `only_with_change` 判定。

### B4. 全量執行時需確保不寫入正式 `clinic.db`、且與夜間排程隔離
- **證據**：AGENTS.md 提到 `isolated_conn` fixture 複製的是正式 `clinic.db`；`cache_stats`/`record_event` 會寫 `config.db_path`（`general.py:189`、`2.8` 節）。PLAN §3 守衛比對的是 `clinic.db` SHA。
- **風險**：全量跑測試時，若 fixture 直接操作正式 `clinic.db`（而非隔離複本），或 `record_event`/統計寫入命中正式庫，會改變 `clinic.db` 的 SHA/內容 → 守衛測試（`test_phase12_acceptance.py`、`test_phase22_e2e_acceptance.py::test_db_sha256_unmodified`）報失敗，且與 Phase 65 無關。此外若夜間批次/排程並行寫庫，基線會動。
- **建議**：W1/W2 執行前確認測試都用隔離庫 fixture；確認排程（nightly/daily_fetch）暫停或至少不與本次全量同時寫 `clinic.db`；並記錄「基線抓取時的 `clinic.db` SHA」以便復查。PLAN §3 守衛已要求 `git checkout HEAD` 後執行，這有助於隔離程式改動，但**資料層**的隔離仍需執行時留意。

### B5. （次要）記憶體變數旗標 → 每頁重載即重顯揭露，屬設計一致性問題
- 非安全風險（偏向安全），但與 PLAN §2 文件不一致，也與「首次互動只顯示一次」的使用者預期不一致。歸入 T1 一併處理即可。

---

## 3. 給 Claude 的討論問題（供斂合時決定，非阻塞）

1. **（關 T1+B1）** 前端旗標現為記憶體變數（非 sessionStorage）。是否接受為「每頁載入顯示一次」並更新 PLAN §2 文件？还是要 executor 把 `consult.js` 改為真 sessionStorage？要不要補一支 Playwright E2E（而非僅 `node --check`）來覆蓋這串實際流程？
2. **（關 T2+T3）** 是否同意補兩類測試以填補 worker 正常/例外與 `answered`/`no_match` 路徑的揭露覆蓋：① 直接 `submit_job(..., patient_llm=<fake>)` 傳非紅旗問句；② 用可命中 FAQ 之問句測 `/query` 的 `answered` 首次/后续。這些屬「加測試」不改 prod 邏輯，可在 PLANCHECK PASS 後由 executor 進行。
3. **（關 T4）** 是否把 PLANCHECK D1 / PRECHECK「7 passed」更正為「9 項、三端點全綠」？
4. **（關 B2+B3）** W2 比對前是否先固定環境並建立「環境相關失敗白名單」，且把 `only_with_change` 的歸因限縮到 Phase 65 改動檔案，以排除既有工作區未 commit 改動的噪音？
5. **（關 B4）** W1/W2 執行時是否明確確認測試隔離於複本庫、並暫停夜間/每日排程以免動到正式 `clinic.db` 守衛 SHA？

---

## 4. 結語

本階段 A 的伺服器端實作乾淨、守則明確、`test_ai_disclosure.py`（9 項）全綠且三端點涵蓋。核心顧慮不在「伺服器邏輯」，而在**真正決定使用者是否看到揭露的前端機制**：文件記載（sessionStorage）與實作（記憶體變數）不符、且完全沒有針對該機制的自動測試（W1.3 以 TestClient 無法驗證，`node --check` 只過語法）。這是我認為最值得 Claude 在斂合時定奪的一點。其餘（T2/T3 的 worker/answered 路徑、B2/B3 的回归比對乾淨度、B4 的資料隔離）皆為可補強的可測性/邊界項目，不構成阻斷。

> 備註：以上為靜態閱讀與既有測試輸出的交叉核對；本檔未執行任何程式改動、未寫入資料庫或基準。

---

## 5. 回報（wrap-up）

- 產出檔：`clinicbrain/.planning/phases/65-ai-disclosure-and-prior-failures/65-DISCUSS-hermes.md`（已寫入，14.8 KB）。
- 回報管道：本檔為官方正式管道；另依派工「回報 pane：`wB:p1`」以 `infra/herdr/report-to-claude.sh` 送出單行摘要通知 Claude（2026-12-02 執行，回傳 `reported to Claude pane wB:p1`）。
- 執行方式：純靜態閱讀 + 既有測試輸出的交叉核對；**未執行程式改動、未做 PLANCHECK、未寫入資料庫或改動基準**。
- 核對佐證：`.venv/bin/pytest tests/test_ai_disclosure.py -q` → **9 passed**；`grep -c sessionStorage src/web/static/consult.js` → **0**。
