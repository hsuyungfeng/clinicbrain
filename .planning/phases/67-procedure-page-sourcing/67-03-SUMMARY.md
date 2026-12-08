# Phase 67-03 Summary (`67-03-SUMMARY.md`)

日期：2026-12-07  
執行者：agy（Executor）  
計畫：`67-03-PLAN.md`

## 變更檔案

- `src/scraper/distill_pipeline.py`：當 `source_kind == "official_web"` 時跳過療程閘門（`_procedure_gate`）與推理樹提煉（`result.tree_gate = "skipped_official_web"`），其餘 FAQ 提煉與安全檢查完全不變。
- `tests/test_official_edu.py`：新增 `test_official_web_skips_procedure_gate_and_non_official_still_gated` 與 `test_official_edu_rejects_non_gov_and_empty_text`。

## `must_haves` 與驗收對照

| 項目 | 狀態 | 證據 |
|---|---|---|
| `source_kind == "official_web"` 跳過療程閘門與推理樹；非 `official_web` 仍被閘門擋下 | PASS | `tests/test_official_edu.py` + `tests/test_tree_gate_visibility.py`：**`13 passed in 1.99s`**。 |
| 保留所有安全檢查、只允許 `*.gov.tw`、無原文不寫入 | PASS | `test_official_edu_rejects_non_gov_and_empty_text` 通過。 |
| 既有 `test_scraper_distill_pipeline.py` | 既有失敗 1 項 | `test_full_pipeline_writes_pending_faq_and_tree` 為 Phase 65 之前即存在之失敗（未修改斷言）。 |
| 副本 `scratch/p67_pilot` 端到端試跑（`https://ihealth.vghtc.gov.tw/media/758`） | **未寫入（0 筆通過）** | `faq_candidates: 8`, `faq_accepted: 0`, `faq_written: (0, 0, 0)`, `official_web_rows: 0`（8 筆候選未通過品質/合規閘門）。 |
| 正式庫 `clinic.db` sha256 保護 | PASS | 前後皆為 `4473539f56cd3ab99c90a98b593306903f4b0a1735a3da5e357766952a96721f`（零寫入）。 |

## 回報

已寫入 `67-03-SUMMARY.md` 並將回報 Claude（pane `wB:p1`）。
