# Phase 76 PLANCHECK：獨立批判性審查

審查者：PlanChecker（Claude）　日期：2026-12-18　審查對象：`76-PLAN.md`（DRAFT）
審查方式：只讀程式碼與測試；未執行 pytest、未修改任何程式碼、未觸碰正式庫 `clinic.db`、未 commit / push。
所有行號為審查當下版本。

---

## 結論：**REVISE**

計畫的方向合理，但在 4 個審查重點中，重點 1、2、3 各有實際攔阻點；重點 4 可行但需補充條件。
另有一個**醫療合規漏洞**（重點 3）必須在執行前修正。以下 B1–B4 修正後，可重新送審。

---

## 攔阻點（必須修訂後才能開工）

### B1. 預設值描述與現況不符，且會打破既有測試（審查重點 1）

- 計畫 76A(1) 寫的是「改為」新預設，但實際現況是：
  - `src/batch/runner.py:74` `skip_video_render: bool = True`
  - `src/batch/runner.py:83` `enable_visual_autodraft: bool = False`
  - `src/batch/runner.py:84` `max_visual_autodraft: int = 3`
- **既有測試會直接失敗**：`tests/test_visual_autodraft_nightly.py:274` 斷言 `assert cfg.enable_visual_autodraft is False`。計畫的預設改為 `True` 後此斷言必然失敗。此檔**不在**計畫第 2 節列出的 `test_batch*` / `test_phase74*` / `test_phase75*` 範圍內，驗收會漏掉。
- **只改 BatchConfig 預設，夜間不會真的變動**：夜間實際入口是 `scripts/run_nightly_batch.py`，其 argparse 的 `--enable-visual-autodraft` / `--skip-video-render` 為 `store_true`，預設 `False`（`run_nightly_batch.py:125-128`、`:390-393` 直接把 args 傳入 BatchConfig）。而 `clinicbrain-nightly.service:22` 的 `ExecStart` 未帶 `--enable-visual-autodraft`。因此計畫若只改 `BatchConfig` 預設，夜間行為不變。
  - 必須同時改 CLI 預設或 `ExecStart`。**改 `ExecStart` 屬於常駐服務／部署變更**，依 `AGENTS.md §0.1` 必須經使用者同意，計畫應列為需確認事項。
- **測試副作用**：多個測試直接建構 `BatchConfig` 且未指定 `skip_video_render`（例如 `tests/test_batch_runner.py`、`tests/test_nightly_web_chain.py`、`tests/test_nightly_full_schedule_e2e.py` 等）。預設改為 `False` 後，這些測試的 `run_batch` 會真正進入 `video_render` 並呼叫 `batch_render_queue`（需 Node / Remotion / ffmpeg），造成測試變慢、不穩或產生檔案副作用。
- **修正建議**：
  1. `BatchConfig` 維持 `skip_video_render=True` 預設；由 CLI 與 `ExecStart`（經使用者同意）明確開啟。
  2. 或在所有非影片測試顯式傳入 `skip_video_render=True`。
  3. 更新 `tests/test_visual_autodraft_nightly.py:274` 並列入驗收清單。

### B2. `video_render` 解耦與 `run_batch` 早退契約衝突（審查重點 2）

- `src/batch/runner.py:842-844`：`for stage in _BATCH_STAGES: if stage.run(ctx): return ctx.summary`。**任一階段回傳 True 即整條管線結束**。
- `llm_unavailable` 與 `budget_exhausted` 都是回傳 True 的早退路徑（`runner.py` 中 `return True` 所在之處，包含 `:441`、`:455`、`:493`、`:542`、`:571`、`:592`、`:601`、`:647-648`、`:669`、`:678`、`:693` 等附近）。
- 因此計畫 76A(3)「`llm_unavailable` 時 `video_render` 仍執行」**無法只靠改預設達成**。需要：
  - 為 `BatchStage` 增加「即使早退仍執行」的旗標（例如 `always_run`），或在早退時仍執行 `video_render`；
  - 明確定義 `summary.status` 語意：當 `status="llm_unavailable"` 而 `videos_rendered > 0` 時，狀態要如何解讀（目前 `status` 語意是「管線為何停止」，計畫需說明是否擴充）。
- **既有測試斷言受影響**：`tests/test_batch_runner.py:173-231`（`test_llm_unavailable_at_health_check`、`test_llm_unavailable_midway`）與 `:321`（`budget_exhausted`）斷言早退後狀態；`tests/test_run_nightly_batch_cli.py:140-161` 斷言 `llm_unavailable` 日誌。計畫須列出這些斷言的修改方式。
- **保底配額未具體化**：計畫 76A(3) 說 `visual_autodraft` 擁有「獨立配額／保留時間窗口」，但目前 `visual_autodraft` 是以 `ctx.budget_exhausted()` 判斷（`runner.py` 中 `_stage_visual_autodraft`，位於 `plan_faq` 之後的 `:656-700` 一帶）。計畫未定義：
  - 保留多少秒（例如從 `time_budget_seconds=3600` 中切出幾秒）；
  - 保留窗口是在前面各階段之前扣除，還是獨立計時；
  - `budget_exhausted` 判斷對象是否改為分桶。
  - 須給出數值與介面，否則無法驗收「不被餓死」。

### B3. 視覺卡分數尺度錯誤，會導致全部變黃燈或誤判（審查重點 3）

- 計畫 76B 1. 判定為 `alignment_score >= 85`，並寫範圍 0–100。
- 實際：`src/visual/harness_optimizer.py:28` `ALIGNMENT_THRESHOLD = 0.85`，`:276` `score = round(min(1.0, max(0.0, score)), 4)`，回傳的 `score` 為 **0.0–1.0**，`passed_threshold` 以 `score >= ALIGNMENT_THRESHOLD`（`:279`）判定。
- 若照字面實作 `score >= 85`，**所有視覺卡都會是黃燈**（0–1 的值永遠不會 ≥ 85）。若實作者誤把門檻寫成 `>=0.85` 再乘 100，又會混淆。
- 計畫第 56 行的測試邊界「分數 84 vs 85」也必須改寫。
- **修正建議**：統一為「引擎內部 0–1、門檻沿用 `ALIGNMENT_THRESHOLD`；API 另以 `alignment_score = round(score * 100)` 輸出百分制」，並在計畫中寫死換算位置與邊界測試（0.84 / 0.85 或 84 / 85 擇一）。
- **`compliance_ok` 來源未定義**：計畫寫「0 合規違規」，但未指定來源函式（`validate_ir`？`score_visual_ir_alignment` 的 `neg_hits`？）。須明列，否則「0 違規」無法機械驗證。

### B4. 綠燈 FAQ 的醫療合規漏洞（審查重點 3，核心）

- 計畫 76B 2. 的綠燈條件為「`validate_single_faq(...)` 通過且 `not is_answer_thin`」。但：
  - `src/ingestion/generate_faq.py:80-84` 簽章預設為 `check_dosage=False, require_doctor_warning=False`。
  - 在此預設下，**用藥劑量／處方建議不檢查**（條件式檢查約在 `generate_faq.py:120-130`）；**「何時該就醫」警訊也不檢查**。
- 系統內其他呼叫者都顯式開啟：`src/scraper/drafts.py:136`（`check_dosage=True`）、`src/scraper/distill_pipeline.py:287`（兩者皆 True）、`src/pageindex/rag_ask.py:262`（`check_dosage=True`）。
- **風險**：照計畫字面實作，含劑量建議或缺就醫警訊的 FAQ 會被判為綠燈。醫師一鍵批次核准時容易整批放行，這是實際的醫療風險。
- **修正建議**：
  1. FAQ 綠燈判定**固定**以 `check_dosage=True, require_doctor_warning=True` 呼叫，並在計畫中寫死。
  2. 增加測試：含劑量句、缺就醫警訊、含簡體、含價格、含禁詞各自必為黃燈。
  3. 批次核准對話框須列出將核准的筆數與主題清單，不可只顯示數量。
  4. 視覺卡綠燈同理，須明列 `compliance_ok` 來源（見 B3）。

---

## 審查重點 4 結論（Remotion 降級）

**可行，有條件通過**：
- 本機已有 `node`（v24.12.0，`/home/hsu/.nvm/versions/node/v24.12.0/bin/node`）與 `/usr/bin/ffprobe`；`video_remotion/` 目錄與 Remotion 依賴目前不存在。
- 降級設計（缺 Node 時回退既有引擎並記 warning）在方向上安全，**但需補充**：
  1. **Remotion CLI 執行失敗**（非缺 Node）同樣要降級，不能只判斷 Node 存在；
  2. 新增的外部 npm 套件須寫明版本與是否進版控，屬需使用者確認事項；
  3. 預設後端維持既有渲染，確保零回歸（計畫已寫）。

---

## 次要問題（建議修訂，不阻擋送審）

- **S1｜phase74 測試前提失真**：`tests/test_phase74_faq_gap_pipeline.py:99-121` 以手動依序呼叫 `_stage_plan_faq` → `_stage_gap_check` 模擬「第一輪 gap_check 在 plan_faq 之後」。gap_check 前置後，註解前提失真，但跨輪持久化斷言仍成立。建議更新註解，並新增「同輪閉環」測試。`tests/test_gap_checker.py:198-199` 只要求 gap_check 早於 `autofill_answers`，前置至 `plan_faq` 之前仍通過。
- **S2｜`innerHTML` 靜態檢查範圍**：`src/web/static/app.js` 目前有 6 處 `innerHTML`（例如 `:1337`、`:1340`、`:1353`、`:1360`、`:1364`）。計畫要求的全域靜態檢查「無 `innerHTML`」會直接失敗。應限縮為本次新增／修改的程式段，或先定義既有程式碼的清理範圍。`src/web/static/visual_engine.js` 目前未見 `innerHTML`。
- **S3｜Qwen4 模型設定**：`src/visual/reel_script.py:189` 確實硬編碼 `"model": "Ornith-1.5-35B"`（計畫正確）。但 `src` 內查無 `CLINICBRAIN_LLM_MODEL` 或 `Qwen4` 字樣。`src/pageindex/llm_client.py` 已有 `/v1/models` 查詢與 TTL 快取（`:25`、`:136-146`），建議直接沿用，不要新增環境變數；並明列查無模型時的降級行為。
- **S4｜76D 副本庫來源未定**：計畫未指定副本來源與 SHA-256 前後比對的具體命令。建議直接引用 `AGENTS.md` 的還原流程（`scripts/clinic_db_dump.py restore`）並明寫副本路徑。
- **S5｜驗收測試檔名範圍**：計畫新增 `tests/test_phase76_nightly_pipeline.py` 與 `tests/test_phase76_pending_triage.py`，但未列入既有 `tests/test_visual_autodraft_nightly.py`、`tests/test_video_queue_cli_and_batch.py`、`tests/test_prefect_flows.py` 的回歸範圍。建議驗收改為全量 `tests/` 相關檔案，透過 `safe_pytest_verify.sh` 執行。

---

## 建議修訂清單（給 Planner）

1. **改寫 76A(1)**：明列 `BatchConfig` 與 CLI（`run_nightly_batch.py`）兩層預設；`ExecStart` 變更列為需使用者同意；更新 `tests/test_visual_autodraft_nightly.py:274`。
2. **改寫 76A(3)**：定義 stage 的 always-run 機制與 `summary.status` 語意；列出 `test_batch_runner.py` 早退斷言的修改方式；給出 `visual_autodraft` 保留時間窗口的數值與介面。
3. **統一 76B 分數尺度**：引擎 0–1、門檻沿用 `ALIGNMENT_THRESHOLD`、API 百分制輸出；明定 `compliance_ok` 來源函式；修正邊界測試。
4. **76B FAQ 綠燈固定** `check_dosage=True, require_doctor_warning=True`，並補上合規邊界測試。
5. **修正 `innerHTML` 檢查範圍**為新增程式段。
6. **非影片測試顯式傳入** `skip_video_render=True`，或保留 BatchConfig 預設（見 B1）。
7. 驗收範圍擴大為既有相關測試檔（見 S5）。

---

## 審查結論

**REVISE**。B1–B4 為必修；S1–S5 建議併入同一次修訂。修訂後請重新送 PlanChecker 審查。

---

## v2 複審（對象：76-PLAN.md REVISED v2，2026-12-18）

### 已確認解決
- **B1**：`skip_video_render` 維持 `True`；`test_visual_autodraft_nightly.py:274` 更新已列入；`ExecStart` 變更已標為需使用者核准。
- **B2**：`BatchStage.always_run`、`visual_reserved_seconds=600.0`（`min(600, budget*0.25)`，目前 `3600` 時為 `600`）與 `BatchSummary.status` 語意不變，方向正確。
- **B3**：`ALIGNMENT_THRESHOLD=0.85` 與 0–1 分數、百分制僅供 UI，已正確區分。`compliance_ok` 三源函式已存在：`validate_ir`（`src/visual/ir.py:125`）、`score_visual_ir_alignment` 的 `neg_hits`、`validate_visual_text`（`src/visual/ir.py:63`）。
- **B4**：FAQ 綠燈固定 `check_dosage=True, require_doctor_warning=True`；確認框含筆數與主題摘要，已解決。
- **S1、S2、S4**（restore 參數 `--dump/--out` 與 `scripts/clinic_db_dump.py:174-176` 相符）、**S3**（沿用 `llm_client` 而不新增環境變數）方向皆已處理。

### 仍需修正（阻擋送審，但皆為規格與範圍問題，不需重新設計）

**R1｜B4 的 FAQ 呼叫簽章寫錯，照抄會 TypeError**
- v2 §1 76B-2 寫 `validate_single_faq(question, answer, check_dosage=True, require_doctor_warning=True)`。
- 實際簽章（`src/ingestion/generate_faq.py:80-84`）為 `validate_single_faq(item: dict, *, check_dosage=False, require_doctor_warning=False)`，第一參數是 dict `{"question": ..., "answer": ...}`，且 `question`／`answer` 不是位置參數。
- 修正：規格改為 `validate_single_faq({"question": q, "answer": a}, check_dosage=True, require_doctor_warning=True)`，並補一條測試確保綠燈路徑使用這兩個旗標（例如 mock 驗證呼叫參數）。

**R2｜B1 的「只改預設」影響面比 v2 驗收清單大**
- `enable_visual_autodraft` 預設由 `False` 改為 `True` 後，所有「建構 `BatchConfig` 而未顯式設定該旗標、又呼叫 `run_batch`」的測試都會進入 `visual_autodraft` 階段並呼叫 LLM。目前已找到的檔案至少包括：`test_batch_runner.py`、`test_faq_regen.py`、`test_general_expansion_e2e.py`、`test_nhi400_batch_generator.py`、`test_nightly_full_schedule_e2e.py`、`test_nightly_gap_cli.py`、`test_nightly_general_batch.py`、`test_nightly_soap_batch.py`、`test_nightly_web_chain.py`、`test_patient_prefill_e2e.py`、`test_patient_prefill_special_e2e.py`、`test_phase12_acceptance.py`、`test_phase16_hardening.py`、`test_phase20_hardening.py`、`test_real_llm_batch.py`。
- v2 驗收 `pytest` 清單只含 `test_batch*`、`test_phase74*`、`test_phase75*`、`test_visual_autodraft_nightly`、`test_video_queue_cli_and_batch`、`test_prefect_flows`，**漏掉上列大部分檔案**。`test_gap_checker.py` 亦未列入。
- 修正：二選一，(a) 上述測試顯式傳 `enable_visual_autodraft=False`；或 (b) 驗收改為全量 `tests/`（經 `safe_pytest_verify.sh`）。建議 (b) 作為最終閘門，並同時做 (a) 以降低既有測試的隱性行為變化。
- 另 `tests/test_prefect_flows.py:246` 斷言 prefect 預設不傳 `--enable-visual-autodraft`，BatchConfig 與 CLI 預設翻轉後，Prefect 層預設與夜間 CLI 預設不一致；v2 需說明是否同步修改 `src/batch/prefect_flows.py:120`（目前預設 `False`）。

**R3｜Qwen4 模型解析的函式未指名**
- `src/pageindex/llm_client.py` 目前沒有公開的「取得目前模型名稱」函式；`/v1/models` 查詢與快取位於 `:136-146` 附近，`_resolve_endpoints()`（`:48`）只回傳端點 URL。
- v2 寫「沿用既有 `/v1/models` TTL 快取」，但實作者無從得知應呼叫哪個函式。
- 修正：規格應指名要新增（或重用）的函式，例如 `get_active_model_id() -> Optional[str]`，回傳 `None` 時走 `reel_script` 的確定性降級；並說明它是否需要新增公開介面（新增公開函式屬跨模組介面，依 `Desktop/CLAUDE.md` 需先列影響清單）。

### 次要（建議順手修）
- 76D 的 `--out /tmp/clinicbrain_p76_ab.db`：Desktop 規範要求臨時檔使用工作區暫存目錄；建議改為 `.planning/.../scratch/` 或明確註明為臨時目錄並於結束後清除。
- 76A-3 的 `llm_budget_exhausted()` 與「跳過後續前置 LLM 階段、直接進入 visual_autodraft」需要明定實作方式：是各 stage 開頭檢查，還是 `run_batch` 層級的旗標。目前寫法可解讀為兩種，影響 `budget_exhausted` 測試（`test_batch_runner.py:321`）的預期。

### v2 複審結論
**REVISE（小幅）**。B1–B4 的設計方向均已解決；R1 為必修（否則 B4 守門實作即會崩潰），R2 與 R3 為必修的規格與驗收範圍問題。三項修正後無需再次設計，可由 Planner 直接修訂送審。

---

## v3 複審（對象：76-PLAN.md REVISED v3，2026-12-18）

### 結論：**APPROVED（附 2 項執行前條件）**

R1–R3 與次要項皆已解決：

- **R1**：FAQ 呼叫簽章已更正為 `validate_single_faq({"question": q, "answer": a}, check_dosage=True, require_doctor_warning=True)`，並要求 mock 測試驗證參數。
- **R2**：`BatchConfig` 維持 `enable_visual_autodraft=False`、`skip_video_render=True`，不破壞既有 `run_batch` 測試與 `prefect_flows` 預設；生產 CLI 改為預設開啟；最終閘門改為全量 `tests/`。
- **R3**：指名新增 `llm_client.get_active_model_id()`，回 `None` 時降級 `reel_script` 確定性 fallback。
- **次要項**：76D 改用 `tempfile.TemporaryDirectory()`；`llm_budget_exhausted()` 在 `enable_visual_autodraft=False` 時等價於 `budget_exhausted()`，保住 `test_batch_runner.py:321`。

### 執行前必須補入計畫的 2 項條件

**C1｜跨模組影響清單實際未寫入**
- v3 §1 76A-4 寫「已列入跨模組影響清單」，但全文搜尋「影響清單」只出現在此句，清單本身不存在。
- Desktop `CLAUDE.md` 規定修改共用介面前須先列影響清單並徵得確認。`get_active_model_id()` 是 `llm_client.py` 的公開新增介面。
- 修正：在計畫 §1 補一張影響清單表，至少列出：`src/pageindex/llm_client.py`（新增函式）、`src/visual/reel_script.py`（唯一呼叫端）、`scripts/run_nightly_batch.py`（CLI 預設翻轉）、`src/batch/runner.py`（BatchStage／BatchContext）、`src/web/static/app.js`／`index.html`（前端）。

**C2｜CLI 預設翻轉後，既有 CLI 測試的行為需顯式釘住**
- `tests/test_run_nightly_batch_cli.py` 多處直接以預設參數呼叫 `cli_main`（例如 `:81`、`:98`、`:121`、`:148`、`:218`、`:230`、`:246`）。`enable_visual_autodraft` 在 CLI 預設翻為 `True` 後，這些測試會真的進入 `visual_autodraft` 階段。
- 全量 `tests/` 閘門會抓到失敗，但計畫未說明處理方式。
- 修正：在計畫中寫明，凡斷言舊行為的 CLI 測試一律顯式加 `--disable-visual-autodraft`；新增測試才驗證預設開啟。

### 不阻擋、可於執行時處理
- `--enable-visual-autodraft` 保留為相容 no-op，須在 CLI help 註明「已是預設」，避免混淆。
- `ExecStart` 變更仍屬需使用者核准的部署項，v3 已正確標記。

### 紅線檢核
- 計畫仍明列正式庫 `clinic.db` 零寫入（SHA-256 前後比對）、不自動 `approve`、不改 `ExecStart`、不重啟 8000 埠、不 commit/push、`textContent` 限制與 CSP 限制。
- `git commit` 與 `git push` 仍須使用者另行授權。

### 最終結論
**APPROVED**。C1 與 C2 須在 Executor 開工前寫入計畫，無需再次送審；由 Planner 自行補入即可開工。
