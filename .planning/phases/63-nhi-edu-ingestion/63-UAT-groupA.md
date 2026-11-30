# 63-UAT — 群 A（edu_json 入庫）Tester 驗收報告

- **Tester**：Hermes（只驗收，不改程式 / 不改候選 / 不寫正式 clinic.db / 不 push / 不 commit）
- **工作目錄**：`/home/hsuyungfeng/DevSoft/clinicbrain`
- **依據**：`63-PLAN.md` §3 驗收條件（群 A 入庫）＋使用者 UAT 指令
- **日期**：2026-11-30
- **結論**：**全部 PASS ✅**（7/7 pytest、乾跑 215/0、複製庫實跑 T4/T6/T-roll、正式庫 sha256 全程未變）

---

## 逐項驗收（附證據）

### 1. pytest mock 測試（T4）→ PASS
指令：`.venv/bin/python -m pytest tests/test_nhi_edu_ingest.py -v`

```
collecting ... collected 7 items
tests/test_nhi_edu_ingest.py::test_validate_candidate_rules        PASSED [ 14%]
tests/test_nhi_edu_ingest.py::test_dry_run_no_write                PASSED [ 28%]
tests/test_nhi_edu_ingest.py::test_ingest_only_edu_fields_and_isolation PASSED [ 42%]
tests/test_nhi_edu_ingest.py::test_backup_and_per_row_rollback     PASSED [ 57%]
tests/test_nhi_edu_ingest.py::test_full_rollback                   PASSED [ 71%]
tests/test_nhi_edu_ingest.py::test_resume_idempotent               PASSED [ 85%]
tests/test_nhi_edu_ingest.py::test_full_rollback_requires_confirm  PASSED [100%]
============================== 7 passed in 1.67s ===============================
```
通過 **7/7**（預期 7）✓。測試用 `:memory:`/`tmp_path`，未觸及正式 `clinic.db`。

### 2. 正式 clinic.db 基線 SHA256 → PASS
```
613bec0bce920901022d52c9dc9fc208bf4de507c3386805f72e861363f6524c  clinic.db
```
與預期一致 ✓。（pytest 後複測仍為此值，未變。）

### 3. 乾跑 `--dry-run`（T3）→ PASS
指令：`.venv/bin/python scripts/ingest_nhi_edu_candidates.py --dry-run`
```
[DRY-RUN] 將入庫 215 支、跳過 0 支；報告：…/63-INGEST-DRYRUN.md
```
- 輸出 **215 入庫 / 0 跳過** ✓
- 產出報告 `63-INGEST-DRYRUN.md`（35.8K），開頭「**將入庫：215 支｜跳過：0 支**」✓
- **未產生** `data/icd10/_nhi_edu_ingest_backup/`（乾跑不寫 DB / 不備份）✓
- 乾跑後正式 `clinic.db` sha256 仍 `613bec0b…`，未變 ✓

### 4. 複製庫實跑（T4/T6/rollback）→ PASS
- **複製**：`cp clinic.db /tmp/uat63_clinic.db`，copy sha256 == 正式庫 `613bec0b…` ✓
- **入庫（寫複本）**：
  ```
  [BACKUP] /tmp/uat63_bk（整庫 + 215 支舊 edu）
  [OK] 入庫 215 支完成（跳過 0）。DB sha 613bec0bce92→4c0ab106afcb
  ```
  備份生成 `/tmp/uat63_bk/`（`clinic.db.bak` 49.8M + `old_edu/` + `backup_manifest.json`）✓；複本 sha 由 `613bec0b…` 變為 `4c0ab106…`（符合「有寫入才變」）✓

- **校驗 `verify_nhi_edu_ingest.py`（唯讀）→ 全部 PASS ✅**：
  ```
  [PASS] ② 入庫 edu_json 與候選逐字相同 — 215/215 相同
  [PASS] ⑤ 候選 applied==true 數 — 215/215
  [PASS] ③ golden/兩 manifest SHA-256 未變 — 全未變
  [PASS] ③b blind/ 缺檔容錯（不崩潰） — blind_labeling_sheet.xlsx:absent；blind_predictions.csv:absent
  [PASS] ① 列數不變 — 399→399
  [PASS] ④ 非目標列完全未變 — 0 變動        （184 非目標列 399−215 全程 hash 不變）
  [PASS] ④ 目標列僅 edu 欄變（其他欄未變） — 0 異常   （content_version/review_status/ir_json 未動）
  [PASS] ① 目標列 edu 已改變數 — 215/215
  === 總結：全數 PASS ✅ ===
  ```
  解讀：恰 **215 列** `edu_json` 變、**184 非目標列**完全不變、`content_version`/`review_status`/`ir_json` 未動、golden/兩 manifest SHA 全未變（blind/ 目前不存在已容錯）、176 略過集未動 ✓

- **rollback `rollback_nhi_edu_ingest.py` → PASS**：
  ```
  [OK] 逐列還原 215/215 支 edu_json
  ```
  逐列還原 `edu_json` + `edu_updated_at`（215/215）✓
  - 檔案層 sha256 變為 `4996b510…`（≠ 原 `613bec0b…`）——**正常**：SQLite header 的 file change-counter 隨交易遞增，邏輯還原不會位元相同。
  - **邏輯層比對**（復原庫 vs  untouched 正式庫，逐表逐列）：49 張表、`LOGICAL CONTENT IDENTICAL: True`、`visual_assets`  differing edu 列 = **0**、`content_version` 集合一致 → **邏輯完全還原** ✓

- **清理**：`/tmp/uat63_clinic.db*` 與 `/tmp/uat63_bk` 已刪除 ✓

### 5. 正式 clinic.db 最終 SHA256 → PASS
```
613bec0bce920901022d52c9dc9fc208bf4de507c3386805f72e861363f6524c  clinic.db
```
與基線（步驟 2）完全一致，**全程未變** ✓

---

## 驗收條件（§3）對應
1. `63-INGEST-DRYRUN.md` 逐支列出將入庫/跳過 → ✅（215/0，35.8K）
2. DB 備份存在、rollback 實測可完整還原 → ✅（`/tmp/uat63_bk` 整庫+逐支；邏輯逐表比對一致）
3. T6 全綠：恰 215 `edu_json` 變 / 其餘列與欄位（含 content_version/review_status）不變 / 候選與 DB 逐字相同 / 真值 SHA 不變 / 176 略過集未動 → ✅
4. 候選 `applied=true` 數==入庫數（215==215）、`--resume`/冪等 → ✅（pytest + verify ⑤）
5. 群 B 影片重算：不属本回合範圍（群 B 需人工關卡 T8/T9，UAT 指令只驗群 A）→ N/A
6. T4 mock 通過；正式 `clinic.db` 未受測試觸及 → ✅（pytest 用 :memory:/tmp_path）
7. 未 push、未 commit、未改程式/候選 → ✅（ Tester 只讀只驗）

## 紅線遵守
- ⛔ 未寫正式 `clinic.db`（所有寫入僅在 `/tmp/uat63_clinic.db` 複本）
- ⛔ 未改任何程式 / 候選 JSON
- ⛔ 未 push / 未 commit
- ✅ 正式 `clinic.db` sha256 全程 `613bec0b…` 未變

---
*Hermes UAT — 群 A — 2026-11-30 — 全部 PASS，可交付 Claude 結案。*
