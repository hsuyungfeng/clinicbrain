# UAT — PR #2 · feat/phase-64-daily-fetch

- **分支 / HEAD**：`feat/phase-64-daily-fetch` @ `801146c`
  （`801146c fix(scraper): count not_approved hosts as skipped by policy`）
- **worktree**：`/tmp/claude-1000/-home-hsuyungfeng-DevSoft/473ab1ee-9843-44c4-8fc0-d880f0794ea5/scratchpad/pr2-wt`
- **基準（base）**：`origin/main` @ `5545867` → `base_main.txt`（64 failed / 2115 passed / 4 skipped / 3 errors，305.61s）
- **驗收範圍**：僅執行測試與往返驗證，未修改任何 repo 追蹤檔案、`clinic.db` 或 `prod.sha256`
- **執行者 / 角色**：Hermes（Tester，獨立驗收）

---

## 1. 環境與前置確認

- 每個 worktree 的 `clinic.db` 為測試複本（`conftest.py` 以 `shutil.copy2(PROD_DB_PATH,...)` 建立隔離複本）。
- `pr2-wt/clinic.db` 於驗收前已存在（52 MB，`faq_cache=1577`，與 base 資料一致）。
- Python：`/home/hsuyungfeng/DevSoft/clinicbrain/.venv/bin/python`（3.12.13）。
- `git status` 於 `pr2-wt` 為 `ok`（無任何已追蹤檔案被改動）。

## 2. 全量 pytest（步驟 2）

**指令：**
```bash
cd pr2-wt
/home/hsuyungfeng/DevSoft/clinicbrain/.venv/bin/python -m pytest tests -q \
  --no-header -p no:warnings -rfE
```
**輸出存放**：`uat_pr2_full.txt`（本次僅讀 summary 行，未回貼完整輸出）。

**關鍵結果（summary 行）：**
```
64 failed, 2120 passed, 4 skipped, 3 errors in 495.07s (0:08:15)
PR2_EXIT=1
```

## 3. 與基準比對 — NEW / FIXED（步驟 4）

以 `FAILED`/`ERROR` 節點 ID（已去除 `[param]` 與 `- assert…` 尾巴）對照 `base_main.txt`：

| 項目 | 數量 | 說明 |
| --- | --- | --- |
| base FAILED/ERROR 節點 | 67（64 failed + 3 errors） | |
| pr2 FAILED/ERROR 節點 | 67（64 failed + 3 errors） | |
| **NEW（pr2 新增失敗）** | **0** | 無 |
| **FIXED（pr2 修復的基準失敗）** | **0** | 無 |
| 三者共有的基準失敗 | 67 | 完全重疊 |

**結論：PR #2 相較基準，NEW = 0、FIXED = 0。測試行為與 baseline 完全一致——無 regressions、無 fix。**

## 4. PASS / FAIL 明細（逐項）

| # | 驗收項目 | 結果 | 證據 |
| --- | --- | --- | --- |
| 1 | 全量測試可執行（PR #2 程式碼） | ✅ PASS | `64 failed, 2120 passed, 4 skipped, 3 errors`，rc=1（失敗來自既有基準測試，非 PR 引入） |
| 2 | 無新增失敗（NEW = 0） | ✅ PASS | node-set(pr2) − node-set(base) = ∅ |
| 3 | 無既有失敗被修复（FIXED = 0） | ⚪ N/A | 同左上；PR #2 為新增 daily-fetch 功能，未觸及既有失敗測試 |
| 4 | 既有 64+3 基準失敗保持不變 | ✅ PASS | 67 個 FAILED/ERROR 節點與 base 完全相同（逐節點比對） |
| 5 | 未改動 repo/clinic.db/prod.sha256 | ✅ PASS | `git status` = `ok`；僅讀取未寫入 |

## 5. 備註（資料一致性）

- PR #2 的程式碼變更（`src/scraper/policy.py`、`src/visual/daily_fetch.py`、`tests/test_daily_fetch.py` 等）與 `faq_cache` 無關；`pr2-wt/clinic.db` 的 `faq_cache=1577` 與 base 一致，無資料干擾。
- 全庫 67 個既有失敗（多為 LLM/browser/OCR 環境相關、`test_phase12`、`test_batch_*`、faq 檢索回歸等）在 PR #2 上逐一模順，屬既有已知失敗，非本次 PR 引入。

---

**UAT 結論：PR #2 通過驗收（PASS）。無 regressions（NEW = 0），全量測試結果與基準一致。**
