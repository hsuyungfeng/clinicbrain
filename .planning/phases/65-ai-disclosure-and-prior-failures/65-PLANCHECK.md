# Phase 65 PLANCHECK：計畫審查報告

- 審查者：agy（planchecker）
- 日期：2026-12-02
- 審查對象：`.planning/phases/65-ai-disclosure-and-prior-failures/65-PLAN.md`
- 結論：**PASS**

---

## 1. 阻斷項（B#）

無阻斷項。計畫目標、工作項目（W1–W3）、驗收條件與唯讀/禁改守則（不改 `prod.sha256`、`clinic.db`、`golden/`、`blind/`）皆明確且可執行。

---

## 2. 討論項（D#）

| 編號 | 項目 | 說明與建議 |
|---|---|---|
| **D1** | `test_ai_disclosure.py` 測試數量與端點覆蓋落差 | 計畫 §2 記載 `tests/test_ai_disclosure.py`「新增 8 項測試（...三個端點首次/後續行為）」，但實測該檔實際為 **7 項測試**，且僅涵蓋 `/api/v1/general/query` 與 `/api/v1/general/consult/jobs`，未涵蓋 `/api/v1/general/consult`。建議執行或驗收時確認是否補齊 `/general/consult` 測試，或於 `65-SUMMARY.md` 紀錄對齊。 |
| **D2** | 工作區含其他未 commit 改動 | `git status` 顯示工作區尚有非 Phase 65 的未 commit 檔案（如 `src/scraper/policy.py`、`src/visual/daily_fetch.py`、`tests/test_daily_fetch.py` 等）。執行 W2 全量回歸比對時，若 `only_with_change` 非空，需區分是否源自這些既有工作區改動。 |
| **D3** | 測試執行器路徑 | 系統預設 `pytest`（Python 3.14.4）缺少 `fastapi`；執行 W1/W2/W3 必須明確使用 `.venv/bin/pytest`（Python 3.12.13）。 |

---

## 3. 回報

- 結果：PLANCHECK 結論為 **PASS**（0 項阻斷、3 項討論）。
- 已寫入 `65-PLANCHECK.md` 與 `65-PRECHECK.md`，並回報 planner（pane `wB:p1`）。
