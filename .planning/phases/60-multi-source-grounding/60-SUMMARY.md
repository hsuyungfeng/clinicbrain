# Phase 60 執行摘要（Multi-Source Grounding）

- **狀態**：已完成（T1–T5 全數完成並通過驗證）
- **工作目錄**：`/home/hsuyungfeng/DevSoft/clinicbrain`
- **日期**：2026-11-29

## 1. 變更清單

| 任務 | 檔案 | 說明 |
| :--- | :--- | :--- |
| T1 | `data/icd10/source_url_map.json` | 建立 `J06.9`、`J45.909`、`H66.90` 的 `nhs` / `medlineplus` / `health99` 對照表 |
| T1 | `data/icd10/source_allowlist.json` | 於 `medlineplus.gov` `path_prefixes` 新增 `/commoncold.html`、`/asthma.html`、`/earinfections.html` |
| T2 | `src/visual/firecrawl_grounding.py` | `extract_and_validate_candidate` 新增 `source_name: Optional[str] = None` 與 `native_zh: Optional[bool] = None`（依 `language == "zh-TW"` 自動切換繁中免翻譯 prompt，不傳 `source_name` 維持原檔名向後相容） |
| T3 | `data/icd10/_candidates/*__*.json` | 既有的 3 份 NHS 候選檔僅以 `mv` 改名為 `*__nhs.json`（未改動內容）；新增 `medlineplus` 3 筆 + `health99` 1 筆共 7 筆候選 |
| T4 | `scripts/eval_grounding_quality.py` | 新增 `summarize_cross_source()`、`_infer_source_name()` 與跨來源 Markdown/JSON 報告輸出 |
| T4 | `reports/grounding/20261129.{json,md}` | 產出跨來源品質報告（含分來源 `llm_grounding_rate`、規則式矛盾檢查與建議主來源提示，不自動合併） |
| T5 | `tests/test_firecrawl_grounding.py` | 新增 4 項 Phase 60 mocked 單元測試 |

## 2. 實測紀錄與缺漏 URL 說明（T1 / T3）

1. **MedlinePlus URL 調整**：
   - 原 `/ency/article/*.htm` 在本地 Firecrawl (`127.0.0.1:3002/v1/scrape`) 出現 `408 Request Timeout`（`SCRAPE_TIMEOUT`）。
   - 改採 MedlinePlus 官方主健康主題頁：`https://medlineplus.gov/commoncold.html`（`J06.9`）、`https://medlineplus.gov/asthma.html`（`J45.909`）、`https://medlineplus.gov/earinfections.html`（`H66.90`），於 Firecrawl 皆快速回傳 HTTP 200，並同步於 `source_allowlist.json` 精確放行這三個路徑前綴。
2. **健康九九 (`health99.hpa.gov.tw`) 覆蓋狀況**：
   - `J45.909`（氣喘）：採用穩定頁面 `https://health99.hpa.gov.tw/health99/Contents?nodeId=97`（`氣喘-慢性病防治館-國民健康署健康九九⁺網站`），遵守 `Crawl-delay: 1`，以繁中免翻譯 prompt 實測萃取成功（`extraction_source=llm`, `fallback_reason=null`）。
   - `J06.9`（一般感冒）與 `H66.90`（急性中耳炎）：於 `health99.hpa.gov.tw` 站內搜尋頁存在 302 迴圈且未查得對應獨立 Detail 衛教頁，依計畫標記為 `null`。

## 3. 跨來源品質報告結果（`reports/grounding/20261129.md`）

- **候選總數**：7 筆（全數維持 `status: "candidate"`、`applied: false`）
- **接地率（Grounding Rate）**：100.00%（7/7）
- **真·原文接地率（`llm`）**：100.00%（7/7，`offline_fallback`：0 筆）
- **規則一致性（Rule Consistency）**：100.00%（7/7）
- **臨床安全 Gate 通過率**：100.00%（7/7）
- **分來源 `llm_grounding_rate`**：`health99` 100.00%（1/1）、`medlineplus` 100.00%（3/3）、`nhs` 100.00%（3/3）
- **主題跨來源對照**：3 個主題均無偵測到跨來源矛盾；建議主來源提示：`J45.909` 為 `health99`，`J06.9` 與 `H66.90` 為 `nhs`（僅供人工審核參考，無自動合併）。

## 4. 驗證與紅線檢查

- **單元測試**：`.venv/bin/pytest tests/test_icd10_primary_care.py tests/test_firecrawl_grounding.py -q` → **40 passed in 12.64s**（0 failed, 0 skipped）。
- **真值／目錄未改動驗證（SHA-256 與 baseline 完全一致）**：
  - `data/icd10/primary_care_36_catalog.json`: `2c0c5d8f525fb1da344c5e348e028b20ae501752afea78e3b5d226beed5eb726`
  - `data/visual/golden/tree_blueprints_49.json`: `c793cc354fcb9ed6e8e94914fbfcfe6b553928c37b6a2706c6ac83df4d128402`
- **未執行動作確認**：未修改 `golden/`、`blind/`、`clinic.db`、`rag.db`、`doctor-toolbox-post/firecrawl/*`，未自動入庫、未 commit、未 push、未重啟服務。
