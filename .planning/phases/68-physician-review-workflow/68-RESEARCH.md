# Phase 68 研究摘要：醫師審核流程

日期：2026-12-05

## 已確認的現況
- 正式庫待審數量：FAQ 0、web_upload 0、推理樹 0。
- 審核工具 `scripts/review_faq.py` 已具備：list（支援 --status、--topic、--source）、show、approve、reject、reset、mark-regen。
- `src/pageindex/faq_review.py` 的 `set_review_status` 寫入 `review_status` 與 `reviewed_at`。
- **缺口一**：沒有審核者欄位，也沒有獨立的審核紀錄表；無法回答「誰在何時核准了哪一筆」。
- **缺口二**：沒有批次上限，list 一次可以列出全部待審內容，醫師難以逐主題完整審完。
- **缺口三**：approve 與 reject 沒有要求填寫原因；駁回後沒有統一的原因代碼。
- 不存在任何 LLM 自動核准的路徑（需以測試證明，列入計畫）。

## 設計決定（建議）
- 新增 `faq_review_log` 表：faq_id、action、reviewer、reason、acted_at。以 CREATE TABLE IF NOT EXISTS 建立，並同步寫入 clinic_schema.sql。
- approve / reject 必須提供 `--reviewer`；reject 必須提供 `--reason`。審核腳本在寫入 faq_cache 的同時寫入紀錄，兩者放在同一交易中。
- list 新增 `--batch N`（預設 20），依 topic_key 排序，讓同主題一次呈現。
- 不改動既有的狀態機與可見性 SQL；只新增紀錄與參數檢查。

## 風險
- 正式庫 schema 變更：需走 Phase 66 的流程（副本演練 → 備份 → 經核准後套用）。
- 既有的 `review_faq.py` 呼叫端（若有腳本依賴現有參數）需要保持相容：新參數需設為必填前先確認。

## 不在本階段範圍
- 內容來源（療程頁）決定：屬 Phase 67。
- 夜間批次是否產生待審內容：需另行決定。

## 核實補充（2026-12-05，Claude 審閱 agy PLANCHECK 後）
- agy 的 PLANCHECK 結論為 PASS，但**未涵蓋網頁後台**：`src/api/routes/admin/faq_review.py` 的 `approve_admin_faq`（L122–127）與 `reject_admin_faq`（L141–146）直接呼叫 `set_review_status`，沒有審核者或原因參數；批次審核亦同（`batch_review_faqs`）。
- 因此 68-01 的「審核者必填」只對 CLI 生效，網頁後台仍可無紀錄地核准與駁回。
- 「4 處呼叫端」的計數不準確：grep 命中的是說明文字與測試名稱，並非實際的 CLI 呼叫。
- 網頁後台以 `verify_admin_key` 認證，這只能證明持有管理金鑰，無法區分是哪一位醫師操作。
- 結論：68-01 在執行前必須修訂，需先決定審核者身分的建立方式（見 68-PLAN 第 7 節）。在此決定之前，不派執行。

## 決定（2026-12-05）
- 目前只有一位審核醫師：審核者由設定值 REVIEW_PHYSICIAN 固定決定，網頁與命令列共用同一檢查點；未設定即拒絕執行。
- 日後多位醫師時，改為每人獨立管理金鑰（需另立計畫）。
- 殘餘缺口：網頁駁回的原因為可選（前端尚未送出）。
- 待使用者提供：REVIEW_PHYSICIAN 的實際值。
