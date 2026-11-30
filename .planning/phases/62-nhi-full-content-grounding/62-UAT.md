# Phase 62 UAT — 獨立驗收報告（Hermes，只驗收不改檔）

- **驗收身分**：Hermes（獨立驗收，只讀不改任何檔、不入庫、不 push）
- **工作目錄**：`/home/hsuyungfeng/DevSoft/clinicbrain`
- **驗收依據**：`.planning/phases/62-nhi-full-content-grounding/62-PLAN.md` §3 六項條件
- **執行時間**：2026-11-30（本次 UAT 回合）

## 總覽

| 條件 | 判決 |
| --- | --- |
| ① URL-MAP 涵蓋 391、逐支標 `source_url`/`skip_reason`/`track`/`tier` | **PASS** |
| ② 有來源成功率 ≥90%、medispa 五類全過（0 違規） | **PASS** |
| ③ medispa 五類規則有 `tests/` 測試、候選含風險揭露（非空） | **PASS** |
| ④ checkpoint＋報告逐支記錄狀態、`--resume` 不重寫 | **PASS** |
| ⑤ mock 測試全綠、紅線 SHA-256 不變、未 push | **PASS** |
| ⑥ 預審分兩組：A 一般 182、B 醫美 33 | **PASS** |

**六項全 PASS。**

## 逐項判決與佐證

### 條件① URL-MAP 涵蓋 391，逐支標 `source_url`/`skip_reason`/`track`/`tier`+完整來源 URL — PASS
- 檔案：`.planning/phases/62-nhi-full-content-grounding/62-URL-MAP.json`
- `mappings` 共 **391** 筆。
- 缺 `source_url` 又缺 `skip_reason` 的筆數：**0**。
- 缺 `track` 的筆數：**0**（`track` 分佈 A=314 / B=77）。
- Track B（醫美）缺 `tier` 的筆數：**0**（`tier` 分佈 1:16 / 2:23 / 3:38）。
- 有 `source_url` 的筆数：**215**（其餘 176 以 `skip_reason` 標記，皆合法）。

### 條件② 有來源成功比例 ≥90%；全數過 medispa_safety_gate 五類擋關（0 違規）— PASS
- 215 筆有 `source_url` → checkpoint 狀態全為 `done`（215/215 = **100%** ≥ 90%）。
- 有來源但非 done 者：**0** 筆。
- 醫美安全閘：33 支 Track B 候選全部 `safety.passed == true`、`violations == []`、`gate_type == "medispa_safety_gate"`。違規數 = **0**。

### 條件③ medispa 五類規則須有 `tests/` 測試，全套候選含風險揭露文字（不可空）— PASS
- 測試檔 `tests/test_medispa_safety_and_track_b.py` 之 `test_medispa_safety_gate_blocks_all_five_categories` 涵蓋全部五類擋關：
  1. `exaggeration_or_superlative`（誇大/最高級）
  2. `price_or_promo_inducement`（價格/促銷誘導）
  3. `guaranteed_outcome_or_dosage`（保證結果/無副作用）
  4. `offlabel_regenerative_claim`（外泌體/再生逾越適應症）
  5. `missing_required_disclosure`（強制正向揭露）
- 33/33 醫美候選皆 `passed==True、violations==[]`，而該閘要求必須同時含「個人體質/效果因人而異」+「術後風險（紅腫/瘀青/併發症）」+「專科醫師評估」三者，故全套候選皆含風險揭露文字（非空）。

### 條件④ checkpoint＋報告逐支記錄狀態（done/no_source/no_source_tcm/no_source_medispa/skip_fail）；`--resume` 不重寫 — PASS
- `_checkpoint.json`：`total_topics=391`、`records` 筆數 **391**。
- `summary`：`done=215 / no_source_tcm=51 / no_source=87 / no_source_medispa=38`。
- 重建驗算：215+51+87+38 = **391** ✅；`records` 各狀態計數與 `summary` 完全吻合。
- Track B 33 支檔案在 checkpoint 狀態全為 `done`（無落碼）。
- 單元測試 `test_batch_resume_skips_existing_done` 已驗證 `--resume` 跳過既有 `done`（只處理未做者）。

### 條件⑤ mock 測試通過（tests 全綠）；紅線 SHA-256 不变（clinic.db＋golden＋兩 manifest）；未 push — PASS
- **pytest（本次 UAT 重跑）**：
  `tests/test_nhi_content_grounding_pilot.py tests/test_nhi_full_grounding_batch.py tests/test_medispa_safety_and_track_b.py -v`
  → **12 passed in 2.41s**（collect 12，pass 12，fail 0）。
  測試全為 mock 且隔離（`tmp_path` 寫入點、`mode=ro` 唯讀連接 clinic.db），不觸及真值。
- **紅線 SHA-256**（tests 前捕捉基線、tests 後重算，皆與 62-QUALITY-REPORT §3「執行後」值一致）：
  | 檔案 | SHA-256 |
  | --- | --- |
  | `clinic.db` | `613bec0bce920901022d52c9dc9fc208bf4de507c3386805f72e861363f6524c` |
  | `data/visual/golden/tree_blueprints_49.json` | `c793cc354fcb9ed6e8e94914fbfcfe6b553928c37b6a2706c6ac83df4d128402` |
  | `data/visual/nhi400_manifest.json` | `5d43057d654c67bd7e9fd890214a17a712b6e707db4be04cbdd7e8705e647afa` |
  | `data/visual/nhi200_v2_manifest.json` | `a3aaeb3a6a1e1061de7440c2a2e5bef25d607eef4203a8a16b950e5ec249d9ce` |
  → 四檔 SHA 全程未變，`clinic.db-wal=0B`。
- **未入庫 / 未 push**：`62-URL-MAP.json`、`_checkpoint.json` 及全部 215 候選皆 **untracked**（未進 git）；`clinic.db` 為未提交修改（M，未 staged/commit）；HEAD `e9b0d87` 無 Phase 62 提交、無 push。

### 條件⑥ 預審分兩組：(A) nhi 一般醫學 182 支一次預審；(B) 醫美／外科 33 支較嚴審核 — PASS
- checkpoint `done` 拆 Track：Track A（`nhi-` 開頭）= **182**；Track B（非 `nhi-`，`tree-*`/`autologous-*`）= **33**。
- 與報告 §4 兩組（A 182 / B 33）吻合。Track B 33 支全經 medispa 五類閘，無一違規。

## 紅線檢查（verbatim，62-PLAN §3 條件5）
> 「紅線 SHA-256 不變（clinic.db + golden + 兩個 manifest）；未 push。」

- clinic.db、`tree_blueprints_49.json`、`nhi400_manifest.json`、`nhi200_v2_manifest.json` 四檔 SHA-256 與報告「執行後」值逐字一致（tests 前基線 = tests 後重算）。✅
- 無 Phase 62 提交、無 push（62 产物皆 untracked，clinic.db 未提交）。✅

## 本次 UAT 未改動任何檔案
全程只讀：僅執行 pytest（12 passed）、sha256sum、讀取 checkpoint/URL-MAP/測試/模組、git 狀態查詢。未改程式、未改候選、未改真值、未入庫、未 push。
