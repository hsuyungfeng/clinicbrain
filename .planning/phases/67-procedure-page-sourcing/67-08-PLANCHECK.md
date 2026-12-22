# Phase 67-08 Plan Check (`67-08-PLANCHECK.md`)

日期：2026-12-07  
審查者：agy（Plan Checker）  
審查範圍：`67-08-PLAN.md`、`67-07-DIAGNOSTIC-CORRECTED.md`、`src/scraper/distill_pipeline.py`、`src/pageindex/text_harness.py`

## 結論

**PASS**

## 阻斷項（Blockers）

無（0 項）。

## 討論項（Discussion Items）

- **D1（判準數值事後擬合風險）**：`relevance >= 0.80` 與 `(0.35*relevance + 0.25*structure)/0.60 >= 0.85` 係依 `67-07-DIAGNOSTIC-CORRECTED.md` 四筆樣本定出，存在對單一樣本事後擬合之風險；後續擴及其他疾病時須持續抽查，不得在執行中事後微調門檻。

## 實測檢核

| 檢核項目 | 結果 | 實測計算與證據 |
|---|---|---|
| (a) 4 筆數據代入新判準計算 | PASS | `#1`: `rel=1.00≥0.80`, `(0.35+0.24)/0.60=0.9833≥0.85` (**PASS**); `#2`: `rel=1.00≥0.80`, `(0.35+0.215)/0.60=0.9417≥0.85` (**PASS**); `#3`: `rel=0.40<0.80` (**FAIL**); `#4`: `rel=1.00≥0.80`, `(0.35+0.245)/0.60=0.9917≥0.85` (**PASS**)。 |
| (b) `official` 參數僅在 `official_web` 傳入 | PASS | `_accept_faq(` 共 4 處匹配（`distill_pipeline.py:225, 322`、`test_scraper_distill_pipeline.py:82, 85`），預設 `official=False`，其他路徑完全不變。 |
| (c) `TEXT_ALIGNMENT_THRESHOLD` 常數未改 | PASS | 計畫明確禁止修改，並以 `git diff` 證明。 |
| (d) 判準事後微調風險 | PASS（附 D1） | 已列為 D1 風險提示。 |
| (e) 測試可執行性 | PASS | `.venv/bin/python -m pytest tests/test_official_edu.py tests/test_tree_gate_visibility.py -q` 可執行。 |
| (f) 正式庫寫入保護 | PASS | 明確禁止寫入正式 `clinic.db`，僅寫 `scratch/p67_pilot`。 |

## 回報

已寫入 `67-08-PLANCHECK.md` 並將回報 Claude（pane `wB:p1`）。
