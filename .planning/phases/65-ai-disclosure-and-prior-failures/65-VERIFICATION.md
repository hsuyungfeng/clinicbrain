---
phase: 65
status: pass
verified: 2026-12-03
verifier: Claude（手動驗證，非 gsd-verifier）
branch: feat/ai-disclosure-first-interaction
head: 9004f43
---

# Phase 65 驗證：AI 助理揭露（首次互動）與既有測試失敗調查

## 目標

依 65-PLAN.md 第 1 節：A. 首次互動揭露；B. 既有失敗調查（不改基準與正式庫）；C. 全量回歸比對（不新增失敗）。

## 與計畫的已記錄偏差

65-PLAN.md §2 描述「請求欄位 `ai_disclosure_shown` + sessionStorage 旗標」。實作後改為**伺服器端 HttpOnly cookie `cb_ai_disclosed`**（見 `src/api/routes/general.py:39-52`），原因是隱私守衛測試禁止前端使用 sessionStorage，且伺服器端判斷可避免用戶端偽造。本驗證以實作為準；PLAN §2 為過時描述，不影響驗收條件的實質內容。

## 驗收條件（PLAN 第 5 節）逐條驗證

| 條件 | 結果 | 證據 |
|------|------|------|
| A：目標測試全綠 | PASS | `.venv/bin/pytest tests/test_ai_disclosure.py tests/test_ai_disclosure_browser.py tests/test_ai_disclosure_live_server.py tests/test_api_general.py tests/test_query_disclaimer_field.py` → 40 passed |
| A：揭露僅在首次互動出現 | PASS | `routes/general.py`：cookie 不存在時才加入 `ai_disclosure` 並設定 cookie；後續請求不回傳（`test_ai_disclosure.py` 三端點的首次／後續測試通過）|
| A：cookie 為 HttpOnly 且預設 Secure | PASS | `httponly=True`，`secure=config.cookie_secure`；`config.py` 預設 `CLINICBRAIN_COOKIE_SECURE=true`；live-server 測試驗證 HttpOnly+Secure |
| A：前端不使用儲存 API | PASS | `grep -c 'sessionStorage\|localStorage\|document.cookie' src/web/static/consult.js` → 0 |
| A：法定免責聲明未被改動 | PASS | `DISCLAIMER_TEXT`、`RED_FLAG_DISCLAIMER_TEXT` 與 origin/main 逐字相同 |
| B：既有失敗已分類、有證據 | PASS | `65-SUMMARY.md` 類別 A–D；`KNOWN-FAILURES.md` 列 9 項 prod 守衛 |
| B：兩項需決策者決定 | PASS | 65-PLAN.md §7 列出（prod 守衛策略、診所 FAQ 期望）；後者已在 PR #1 修正 |
| C：全量比對無新增失敗 | PASS | 全量 65 失敗節點 vs main 基準 67 → NEW = 0；FIXED = 2（`test_query_disclaimer_field` 兩項）|
| 未 commit 正式庫、未改基準雜湊 | PASS | `git diff --name-only origin/main..HEAD` 未含 `clinic.db`、`prod.sha256`、`golden/`、`blind/` |

## 實際執行的檢查

- 相關測試：40 passed。
- 全量測試：62 failed、2135 passed、4 skipped、3 errors（344.85s）；與 main 基準比對無新增節點。
- 9 項 prod 守衛失敗仍存在，與 KNOWN-FAILURES.md 一致（決策為維持現狀）。

## 未能自動驗證 / 後續追蹤

- 前端揭露在真實瀏覽器中的顯示已由 live-server E2E 覆蓋；視覺呈現（版面）未做人工檢視。
- 9 項 prod 守衛的長期策略尚未決定（待你決定：更新基準或改為快照比對）。

## 結論

所有 PLAN 驗收條件皆有證據支持，狀態為 **pass**（附已記錄的 §2 設計偏差與 9 項已知失敗）。
