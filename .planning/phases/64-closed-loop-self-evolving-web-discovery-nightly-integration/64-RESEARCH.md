# Phase 64 研究摘要：閉環自我進化網路搜尋

日期：2026-12-04　範圍：clinicbrain（唯讀調查，未修改程式或正式庫）

## 1. 現況量測（已驗證）

| 指標 | 數值 | 來源 |
|---|---|---|
| 候選診所網站池 | 7,202 間 | `load_candidate_sites()`（doctor-toolbox-post/clinics.db，`ORDER BY scraped_at DESC LIMIT 500` 的池機制需另行確認） |
| `web_research_cache` 筆數 | 24（全為 `distilled`） | `clinic.db` 唯讀查詢 |
| 最後一次 web 寫入 `faq_cache` | 2026-10-28 | `created_at` 分組 |
| web 來源 FAQ 審核 | approved 766 / rejected 143 | `faq_cache.review_status × source_type` |
| 待簽核 FAQ | 2（`llm_generated`、`pending`） | 同上 |
| 推理樹 `web_upload` 產出 | 1 棵（累計） | `batch` 日誌 `trees_written` |
| 夜間 12/03 | `faq_topics_planned=0`、`gap_checked=0`、`trees_planned=0`、`videos_skipped=398` | `logs/nightly_batch/nightly-20261203-033000.log` |
| 夜間 12/04 | `prefill_generated=2`、`prefill_rejected=3`（insufficient 1） | `nightly-20261204-033002.log` |
| Prefect `clinicbrain-web-research` | `cron 15 4 * * 3,0`，`limit: 10`，最近成功 Run 2026-12-01 20:14 UTC | `prefect.yaml`、flow-run logs |

## 2. 結構性缺口

1. **發現量不足**：每次 10 間、每週 2 次，約 20 間/週；7,202 間需約 6.9 年。
2. **沒有回饋**：`faq_cache.review_status` 與 `source_type='web_upload'` 已能提供接受/拒絕標籤，但候選排序未使用。
3. **夜間鏈與網路鏈分離**：`run_nightly_batch.py` 不呼叫 `run_web_research_batch.py`；兩者在不同 Prefect deployment 內執行，互不共享時間預算。
4. **主題來源單薄**：`topic_selection_info unmapped_count=0`，`gap_check` 無候選，FAQ 主題僅能靠 `patient_prefill`（診所 3503264627 的 backlog 44 題，其中大量被拒）。
5. **動畫為下游**：渲染只對新樹/新 FAQ 生效；樹來源斷了，動畫就斷。`videos_skipped=398` 屬快取跳過，行為正確。
6. **無效生成**：`patient_prefill.py` 內 `insufficient_evidence`（約 L54）與 `dosage_or_prescription`（約 L68）在生成後才判定；`faq_generator.py` L289 僅對 `missing_doctor_warning`/`dosage_or_prescription` 重試。
7. **無漏斗觀測**：沒有按階段計數、沒有連續零值告警。

## 3. 已排除的假設

- 循環匯入（`circular import`）是 11/25 舊錯誤，`764fa13` 已修；目前 `import scripts.run_web_research_batch` 無錯誤。但仍有多個模組從 `src.api.routes.query` 匯入 `deep_mask_prices`，屬殘留風險，納入 64-04 的清理項。
- 「薪資」主題在 repo 內無相關內容，本研究假定「薪资」指網路搜尋新資料管線；若指特定主題需另行確認。

## 4. 設計決策（建議）

| 議題 | 建議 | 理由 |
|---|---|---|
| 發現來源 | 優先 `sitemap.xml`（含 `robots.txt` 的 `Sitemap:`），退回首頁連結 | 可列舉完整 URL，避免只抓首頁 |
| 每日量 | 20–30 間/日，可由參數調整 | 與 LLM 時間預算及人工簽核量匹配 |
| 排序訊號 | 以 `(網域, 頁面類型, 療程類別)` 為標籤，平滑後的接受率為權重 | 有 909 筆 web 標籤，足以估計 |
| 單一寫入路徑 | 所有寫入仍經 `upsert_faqs` / `upsert_trees`，`source_type='web_upload'` | AGENTS.md 規定 |
| 人工簽核 | 不自動核准；排序只影響「下一輪抓什麼」 | 醫療內容必須醫師簽核（CLAUDE.md、AGENTS.md） |
| Prefect 切換 | 整合完成後暫停 `clinicbrain-web-research` schedule，避免雙跑 | `prefect.yaml` 單一擁有者原則 |
| 併發 | 網路與夜間共用 `src.batch.db_lock` 與時間預算 | 既有鎖機制 |

## 5. 風險

- sitemap 缺失或格式不一，需降級策略。
- 排序若過度偏向單一網域，會降低多樣性；需設最低探索比例（例如 20% ε-探索）。
- 拒絕標籤偏差：拒絕可能來自 LLM 而非內容本身，需以拒絕原因分桶後再計權。
- 正式庫寫入：所有驗證以 `--dry-run` 或隔離複本進行，正式寫入需 `--allow-prod-db` 並先備份。

## 6. 待決事項（需使用者確認，不阻擋規劃）

1. 是否在整合完成後暫停 Prefect `clinicbrain-web-research` 排程（會改變排程擁有者）。
2. 每日切片預設量：建議 25。
3. ε-探索比例：建議 0.2。
