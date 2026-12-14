# Phase 70 PLANCHECK-r2（agy，2026-12-14）

**結論：PASS**（阻斷項 0 項；討論項 2 項）

## r2 範圍變更核對（唯讀）
1. **後端 API 與權限模式**：
   - `src/api/routes/admin/faq_review.py` 採用 `verify_admin_key`（`src/api/dependencies.py`）與 `REVIEW_PHYSICIAN` 審核者模式；計畫第 3.4 節的 `src/api/routes/admin/tree_regen.py` 沿用此模式且與 `src/batch/tree_regen_queue.py` 共用核准/駁回邏輯，不分叉，可行 ✔。
   - 路由 `/api/v1/admin/review/trees/regen*` 經搜尋 `src/api/`，與既有 `/review/faqs` 及 `/refresh/proposals`（`src/api/routes/admin/refresh.py`）無衝突 ✔。
2. **前端 UI 結構**：
   - `src/web/static/` 為 `index.html` + `app.js` 結構（既有 `app.js:3032` 已有 `refresh/proposals` 分頁與 approve/reject 呼叫模式），新增「推理樹待審」分頁可行 ✔。
3. **測試與安全邊界**：
   - T10–T11 涵蓋 API 列表、stale 409、缺 reason 422、未設 `REVIEW_PHYSICIAN` 拒絕，以及副本服務實測；第 4.1 節明定正式 `clinic.db` 遷移前須明確確認與先備份（`cp clinic.db clinic.db.bak-<日期>`），且不得部署到 8002 正式服務 ✔。

## 阻斷項
- 0 項。

## 討論項（非阻斷）
- **D1（文件小不一致）**：第 2 節「非目標」第 2 行仍殘留「不做網頁 UI，先提供 CLI」，第 7 節第 2 項仍寫「目前預設：本階段只做 CLI」，與修訂紀錄 r2 及第 3.4 節矛盾；不影響實作與驗收，建議結案時順手更新文案。
- **D2（T11 副本服務啟動）**：T11 需於測試副本啟動服務實測，執行前須依計畫取得使用者同意，不得觸及 8002 正式服務或正式 `clinic.db`。
