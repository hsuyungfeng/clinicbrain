# UAT — PR #3 · chore/track-clinic-sql-dump

- **分支 / HEAD**：`origin/chore/track-clinic-sql-dump` @ `f33bf63`
  （`f33bf63 chore(db): move clinic.db ignore entry to avoid merge conflict`）
- **worktree**：`/tmp/claude-1000/-home-hsuyungfeng-DevSoft/473ab1ee-9843-44c4-8fc0-d880f0794ea5/scratchpad/pr3-wt`（驗收時以 `git worktree add --detach … origin/chore/track-clinic-sql-dump` 建立）
- **基準（base）**：`origin/main` @ `5545867` → `base_main.txt`（64 failed / 2115 passed / 4 skipped / 3 errors，305.61s）
- **驗收範圍**：僅執行測試與往返驗證，未修改任何 repo 追蹤檔案、`clinic.db`（正式/基準）或 `prod.sha256`
- **執行者 / 角色**：Hermes（Tester，獨立驗收）

---

## 1. 環境與前置確認

- `pr3-wt` 建立後無 `clinic.db`；依 PR #3 設計以本庫自有 `db/clinic_dump.sql` 還原出測試複本：
  ```bash
  cd pr3-wt
  /home/hsuyungfeng/DevSoft/clinicbrain/.venv/bin/python scripts/clinic_db_dump.py \
    restore --dump db/clinic_dump.sql --out clinic.db
  ```
  產生 `clinic.db`（46.5 MB）。`git status` 為 `ok`，且 `clinic.db` 已被 `.gitignore` 忽略（`check-ignore clinic.db` → 命中），故此為未追蹤測試檔案，非改動已追蹤檔案。
- Python：`/home/hsuyungfeng/DevSoft/clinicbrain/.venv/bin/python`（3.12.13）。

> **資料差異備註（重要，非 bug）**：`pr3-wt/clinic.db` 的 `faq_cache = 1621`，base 為 `1577`（+44）。經拆解，全部 44 筆差異皆為 `source_type='llm_generated'` 且 `clinic_id=NULL` 的一般 FAQ（main 574 → pr3 618；`clinic_upload` 94、`web_upload` 909 完全一致）。這是 PR #3 分支提交的 dump 快照較新、夜間批次多寫入的 FAQ，**非程式碼變更**。因全部為 NULL-clinic 的 llm_generated 列，不影響 clinic_id 過濾、vendome/clinic_upload 計數、自命中檢索等測試。

## 2. 全量 pytest（步驟 2）

**指令：**
```bash
cd pr3-wt
/home/hsuyungfeng/DevSoft/clinicbrain/.venv/bin/python -m pytest tests -q \
  --no-header -p no:warnings -rfE
```
**輸出存放**：`uat_pr3_full.txt`（本次僅讀 summary 行，未回貼完整輸出）。

**關鍵結果（summary 行）：**
```
64 failed, 2121 passed, 4 skipped, 3 errors in 522.30s (0:08:42)
PR3_EXIT=1
```

## 3. 與基準比對 — NEW / FIXED（步驟 4）

以 `FAILED`/`ERROR` 節點 ID 對照 `base_main.txt`：

| 項目 | 數量 | 說明 |
| --- | --- | --- |
| base FAILED/ERROR 節點 | 67（64 failed + 3 errors） | |
| pr3 FAILED/ERROR 節點 | 67（64 failed + 3 errors） | |
| **NEW（pr3 新增失敗）** | **0** | 無 |
| **FIXED（pr3 修復的基準失敗）** | **0** | 無 |
| 三者共有的基準失敗 | 67 | 完全重疊 |

**結論：PR #3 相較基準，NEW = 0、FIXED = 0。測試行為與 baseline 完全一致——无 regressions。**
（pass 數 2121 = base 2115 + 6：新增的 6 個 dump/nightly 測試全數通過，已於步驟 5 驗證。）

## 4. 步驟 3（PR #3 專屬）— 新增測試 + export/restore 往返

### 4a. 新增兩個測試檔（隔離、不觸及 repo 檔案）
```bash
cd pr3-wt
/home/hsuyungfeng/DevSoft/clinicbrain/.venv/bin/python -m pytest \
  tests/test_clinic_db_dump.py tests/test_nightly_dump_export.py -q \
  --no-header -p no:warnings
```
**結果：**
```
6 passed in 2.59s
```
✅ `test_clinic_db_dump.py`（round-trip 行/F TS/trigger/blob 保留、contentful FTS 不遺失、匯出確定性）與 `test_nightly_dump_export.py`（`export_default_dump` 僅對預設 DB、非預設略過、匯出失敗回傳非 0）**全部通過**。兩個檔案皆以 `tmp_path` / `monkeypatch` 隔離，未寫入 `db/clinic_dump.sql`。

### 4b. export / restore 往返（基底表筆數對照；只寫 temp 路徑）
```bash
cd pr3-wt
# 匯出到 temp（--out 指定 temp，絕不覆寫 repo 的 db/clinic_dump.sql）
/home/.../.venv/bin/python scripts/clinic_db_dump.py export --db clinic.db --out <tmp>/roundtrip.sql
# 還原到 temp
/home/.../.venv/bin/python scripts/clinic_db_dump.py restore --dump <tmp>/roundtrip.sql --out <tmp>/roundtrip.db
```
**過程與結果：**
- `clinic.db`（46.5 MB）→ `roundtrip.sql`（27.8 MB）→ `roundtrip.db`（46.5 MB）
- **`git status` 對 `db/clinic_dump.sql` = `ok`（repo 匯出檔未被觸及）**
- 基底表筆數比對（source `pr3-wt/clinic.db` vs restored `roundtrip.db`）：**0 個差異**（17 個基底表全數一致），雙邊 `PRAGMA integrity_check = ok`。
- 關鍵表抽查：

| 表 | source | restored | 結果 |
| --- | --- | --- | --- |
| drugs | 7573 | 7573 | OK |
| service_items | 2669 | 2669 | OK |
| page_index_trees | 92 | 92 | OK |
| faq_cache | 1621 | 1621 | OK |
| visual_assets | 399 | 399 | OK |
| clinic_info | 4 | 4 | OK |

✅ export/restore 往返**忠實保留所有基底表筆數**與 integrity，PR #3 的核心交付（`scripts/clinic_db_dump.py` 匯出／還原工具 + SQL dump 版控遷移）驗收通過。

## 5. PASS / FAIL 明細（逐項）

| # | 驗收項目 | 結果 | 證據 |
| --- | --- | --- | --- |
| 1 | 全量測試可執行（PR #3 程式碼） | ✅ PASS | `64 failed, 2121 passed, 4 skipped, 3 errors in 522.30s`，rc=1（既有基準失敗，非 PR 引入） |
| 2 | 無新增失敗（NEW = 0） | ✅ PASS | node-set(pr3) − node-set(base) = ∅（67 vs 67 逐節點相同） |
| 3 | 無既有失敗被修复（FIXED = 0） | ⚪ N/A | 同左上；PR #3 為 chore(db) 遷移，未改業務邏輯 |
| 4 | 既有 64+3 基準失敗保持不變 | ✅ PASS | 67 個 FAILED/ERROR 節點與 base 完全相同 |
| 5 | 新增 dump/nightly 測試通過 | ✅ PASS | `6 passed in 2.59s` |
| 6 | export/restore 往返資料一致 | ✅ PASS | 0 基底表差異（17 表）、`integrity_check = ok`、repo dump 未觸及 |
| 7 | 未改動 repo/clinic.db/prod.sha256 | ✅ PASS | `git status` = `ok`；`check-ignore clinic.db` 命中；`prod.sha256` 未寫入（僅讀取） |

## 6. 資料干擾評估

- 如 §1 備註，pr3 僅多 44 筆 NULL-clinic 的 `llm_generated` FAQ（夜間批次較新快照），非程式碼變更。
- 67 個 FAILED/ERROR 節點與 base 完全一致，代表這些既有失敗（LLM/browser/OCR、`test_phase12`、`test_batch_*`、faq 檢索回歸等）在 PR #3 上逐一模順——**未因 +44 FAQ 而产生任何 NEW/FIXED 翻動**。

---

**UAT 結論：PR #3 通過驗收（PASS）。無 regressions（NEW = 0）、既有 64+3 失敗保持不變；新增 6 個測試通過；export/restore 往返資料完整（0 差異、integrity ok）。**
