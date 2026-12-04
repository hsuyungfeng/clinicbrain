# Phase 64-01 執行摘要（`64-01-SUMMARY.md`）

日期：2026-12-04  
執行者：agy（Executor）  
Commit：`6803584`（`feat(discovery): add sitemap discovery and daily slice`）

## 1. 完成任務

- **Task 1（`src/scraper/sitemap_discovery.py`、`tests/test_sitemap_discovery.py`）**：
  - 實作 `parse_sitemap_xml()` 支援 `<urlset>` 與 `<sitemapindex>`（上限 2,000 URL），壞 XML 回傳空清單。
  - 實作 `discover_urls()` 依序嘗試 `robots.txt` 的 `Sitemap:` 與 `/sitemap.xml`（遞迴上限 2 層、同 host 過濾），無 sitemap 時記錄 `discovery_fallback` 日誌。
  - 新增 4 項單元測試（`httpx.MockTransport`）。
- **Task 2（`scripts/run_web_research_batch.py`、`src/db/clinic_schema.sql`）**：
  - 新增 `web_discovery_queue`（`CREATE TABLE IF NOT EXISTS`），並依 `64-PLANCHECK.md` D1 同步寫入 `src/db/clinic_schema.sql`。
  - 新增 `--daily-slice`（預設 25，0 表示停用發現並沿用 `--limit`），實作 `select_daily_slice()` 與 `_mark_queue_attempted()` 確保輪轉。

## 2. 測試與驗證摘要

- `.venv/bin/python -m pytest tests/test_sitemap_discovery.py -q`：`4 passed in 1.44s`。
- 隔離複本驗證（`scratch/p64_replica/clinic.db`）：`--dry-run --daily-slice 25` 回傳 `would_consider: 25` 與 25 筆 `slice_urls`。
- 正式 `clinic.db` sha256：`b0559adff71ab60aafaa0b61ad2771db81be33b88d05b46f87ea383d07f96af6`（未變動）。

## 3. 偏離計畫之處

- 依 `64-PLANCHECK.md` D1 討論項，同步將 `web_discovery_queue` 定義補入 `src/db/clinic_schema.sql`。

## 4. 回報

已寫入 `64-01-SUMMARY.md` 並透過 herdr 回報 Claude（pane `wB:p1`）。
