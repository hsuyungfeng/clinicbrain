# 64-PRECHECK：環境與實測證據

> 實測者：agy（Plan Checker）｜日期：2026-12-01｜性質：全程唯讀

## 1. `_nhi_edu_candidates/` 待預審數實測

- **目錄**：`clinicbrain/data/icd10/_nhi_edu_candidates/`
- **實測結果**：
  - `.json` 總檔案數：`216`
  - 狀態欄位分布：`{'candidate': 215, 'NO_STATUS': 1}`
- **結論**：`215` 仍為待預審數，但計算口徑必須使用 `status == 'candidate'`，不可使用檔案總數（否則會誤計為 `216`）。

## 2. `health99.hpa.gov.tw` 白名單 `path_prefixes` 風險

- **檔案**：`clinicbrain/data/icd10/source_allowlist.json`（第 28–34 行）
- **實測內容**：`"path_prefixes": ["/"]`
- **風險**：相較於 `medlineplus.gov`（`/ency/` 等）與 `www.nhs.uk`（`/conditions/` 等），`"/"` 會放行 `health99.hpa.gov.tw` 全站所有路徑，可能誤抓非衛教頁面或表單／搜尋路徑。

## 3. `firecrawl_grounding.py` 現有 allowlist 檢查位置

- **檔案**：`clinicbrain/src/visual/firecrawl_grounding.py`
- **行號**：
  - 第 31 行：`from src.scraper.policy import PolicyError, check_url_allowed, load_allowlist`
  - 第 105–106 行：`allowlist = load_allowlist(allowlist_path)` → `check_url_allowed(url, allowlist)`
  - 第 114–127 行：`scrape_authoritative_markdown` 前置呼叫上述檢查。
- **判斷**：T1 的 `review_status == "approved"` 檢查應實作於 `src/scraper/policy.py` 的 `check_url_allowed`（或 `firecrawl_grounding.py` 呼叫 `check_url_allowed` 處）。
