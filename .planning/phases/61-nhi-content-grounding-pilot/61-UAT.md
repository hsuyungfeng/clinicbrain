# 61-UAT：nhi 內容接地 Pilot 獨立驗收報告（唯讀，Hermes 執行）

- **驗收者**：Hermes（Tester，Ornith-1.5-35B 本地）
- **日期（UTC）**：2026-11-30
- **範圍**：只讀驗收 61 各項收斂條件，**未修改任何程式／資料／產出**。
- **工作目錄**：`/home/hsuyungfeng/DevSoft/clinicbrain`
- **輸入檔**：`.planning/phases/61-nhi-content-grounding-pilot/` 下 `61-PLAN.md`、`61-SUMMARY.md`、`61-QUALITY-REPORT.md`、`61-PILOT-LIST.json`

## 驗收結論：全部 PASS

| # | PLAN §4 項目 | 結果 | 一手證據 |
| :--- | :--- | :--- | :--- |
| 1 | `61-PILOT-LIST.json` 恰 10 支＋每支 `source_url` | **PASS** | 檔内 `count=10`，`topics` 陣列 10 筆，每筆 `source_url` 皆為非空 NHS 網址（無 null） |
| 2 | `_nhi_edu_candidates/` 候選具 provenance＋`safety.status=PASS`＋`status=candidate`＋`applied=false` | **PASS** | 目錄內 10/10 檔案，逐檔檢查全部欄位皆成立（見下） |
| 3 | `61-QUALITY-REPORT.md` 列每支「現有 edu vs 候選」可改善點 | **PASS** | 10 行表格每行含可改善點；另以 `clinic.db` 現值 vs 候選獨立重算 4 支旁白長度，與報告逐字吻合 |
| 4 | 重算 golden/manifest/clinic.db SHA-256 與 SUMMARY §3 一致 | **PASS** | 4 檔 hash 全數與 SUMMARY §3 第 35–38 行完全相同（見下） |
| 5 | 獨立重跑 `tests/test_nhi_content_grounding_pilot.py` | **PASS** | `.venv/bin/pytest … -q` → `4 passed in 1.54s` |
| 6 | `git status --porcelain` 僅新增 phase61／候選／腳本／測試；`M clinic.db`、`M swap_phase11_restaged.py` 為 Phase 11 遺留 | **PASS（註記）** | git status 見下 |

---

## 1. 清單查證（61-PILOT-LIST.json）
`count=10`；`topics` 10 筆，每筆含 `topic_key` / `icd10` / `disease_name` / `source_name=nhs` / `source_url`。
`source_url` 全部為 `https://www.nhs.uk/conditions/…`，**無 null、無空值**。✓

## 2. 候選 provenance 與狀態查證（逐檔）
`data/icd10/_nhi_edu_candidates/` 內 **10 支**（100%），逐檔 JSON 檢查結果：

| 檔 | provenance 四欄（source_url / fetched_at_utc / markdown_sha256 / license） | sha 長度 | safety.status | status | applied |
| :--- | :--- | :--- | :--- | :--- | :--- |
| nhi-w001-j06-9 | ✅ 全滿 | 64 | PASS | candidate | false |
| nhi-w002-j02-9 | ✅ 全滿 | 64 | PASS | candidate | false |
| nhi-w003-j0390 | ✅ 全滿 | 64 | PASS | candidate | false |
| nhi-w004-j01-90 | ✅ 全滿 | 64 | PASS | candidate | false |
| nhi-w005-j11-1 | ✅ 全滿 | 64 | PASS | candidate | false |
| nhi-w008-j20-9 | ✅ 全滿 | 64 | PASS | candidate | false |
| nhi-w010-j18-9 | ✅ 全滿 | 64 | PASS | candidate | false |
| nhi-w011-j30-9 | ✅ 全滿（license="UK Open Government Licence v3.0 (OGL)"） | 64 | PASS | candidate | false |
| nhi-w201-j05-0 | ✅ 全滿 | 64 | PASS | candidate | false |
| nhi-w210-k21-9 | ✅ 全滿 | 64 | PASS | candidate | false |

**10/10 全 PASS**。未寫入 `clinic.db`（`applied=false`）。

## 3. 品質報告可改善點查證（獨立重算，防造假）
`61-QUALITY-REPORT.md` 每支「可改善點」欄皆含 provenance／紅旗增項／旁白長度變遷。
以 `clinic.db`（唯讀）現有 `edu_json` 的 `s1_caption+s2_caption+s3_caption` 字數 vs 候選同名欄位獨立重算，抽樣 4 支與報告逐字吻合：

| topic | DB 現有(舊) | 候選(新) | 報告記載 | 吻合 |
| :--- | :--- | :--- | :--- | :--- |
| nhi-w011-j30-9 | 156 | 156 | `156 -> 156` | ✅ |
| nhi-w008-j20-9 | 145 | 236 | `145 -> 236` | ✅ |
| nhi-w001-j06-9 | 147 | 186 | `147 -> 186` | ✅ |
| nhi-w005-j11-1 | 143 | 175 | `143 -> 175` | ✅ |

報告數字有實測依據，非臆造。

## 4. SHA-256 校驗（與 SUMMARY §3 比對）
```
613bec0bce920901022d52c9dc9fc208bf4de507c3386805f72e861363f6524c  clinic.db
c793cc354fcb9ed6e8e94914fbfcfe6b553928c37b6a2706c6ac83df4d128402  data/visual/golden/tree_blueprints_49.json
5d43057d654c67bd7e9fd890214a17a712b6e707db4be04cbdd7e8705e647afa  data/visual/nhi400_manifest.json
a3aaeb3a6a1e1061de7440c2a2e5bef25d607eef4203a8a16b950e5ec249d9ce  data/visual/nhi200_v2_manifest.json
```
四檔 hash 與 SUMMARY §3 第 35–38 行**完全一致** → 真值檔與 `clinic.db` 本體內容未變（紅線守牢）。

## 5. 單元測試（獨立重跑）
```
$ .venv/bin/pytest tests/test_nhi_content_grounding_pilot.py -q
4 passed in 1.54s
```
（SUMMARY 記 `4 passed in 1.58s`，秒數差異屬正常浮動，結果一致。）

## 6. git status 查證（紅線守牢）
```
M clinic.db
 M scripts/swap_phase11_restaged.py
?? .planning/phases/61-nhi-content-grounding-pilot/
?? data/icd10/_nhi_edu_candidates/
?? scripts/ground_nhi_edu_pilot.py
?? tests/test_nhi_content_grounding_pilot.py
```
- 新增（`??`）4 項：phase61 目錄、候選目錄、`ground_nhi_edu_pilot.py`、`test_nhi_content_grounding_pilot.py` —— **全部為本 phase 產出**。✓
- `M clinic.db`（staged M）與 `M scripts/swap_phase11_restaged.py` —— **屬 Phase 11 遺留**（SUMMARY §3 已確認 clinic.db 內容 hash 未變；swap 腳本為 Phase 11 重排遺物），非本 phase 產出，**僅註記，不計失敗**。
- 無 golden/、blind/、其他 manifest 的 `M`；無 `.planning` 之外全域改動。

## 紅線守牢確認（唯讀驗收）
- ✅ `clinic.db`、`golden/tree_blueprints_49.json`、兩個 manifest 的 SHA-256 未變（§4 實測）。
- ✅ 候選一律 `applied=false`，未寫回 `edu_json`、未入庫。
- ✅ 未觸及藍圖／scene／影片、未排程、未 push、未重啟。
- ✅ 本驗收過程純唯讀，未對任何檔案執行寫入。

---

## 逐項結果總表
1. 清單 10 支＋來源 URL …… **PASS**
2. 10/10 候選 provenance+safety/candidate/applied …… **PASS**
3. 品質報告逐支可改善點（獨立重算吻合）…… **PASS**
4. SHA-256 未變（比對 SUMMARY §3）…… **PASS**
5. pytest 4 passed …… **PASS**
6. git status 新增僅本 phase 檔案（Phase 11 遺留已註記）…… **PASS**

**驗收結果：6/6 全項 PASS，Phase 61 達斂條件全部滿足。**
