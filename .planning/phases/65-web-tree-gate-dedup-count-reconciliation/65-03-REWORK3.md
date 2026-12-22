# 65-03 第三次返工：乾淨副本實跑（Claude 指示）

前次實跑無效：副本起點已含 08:45–09:00 舊試跑的 38 筆 FAQ 與 35 筆 web_research_cache，頁面雜湊相符而全數 skipped_unchanged，沒有任何寫入；表格數字取自舊快取，非本次輸出。

步驟（只寫副本）：
1. 由正式庫 `clinic.db` 以 backup API 複製到新目錄 `scratch/p65_replica_clean/clinic.db`（不得使用 scratch/p65_replica_run）。
2. 只在該副本中清空 `web_research_cache`（DELETE FROM web_research_cache）；不得清空正式庫。
3. 記錄起始列數（faq_cache 總數、web_upload 數），並保存起始快照的 sha256。
4. 執行：`.venv/bin/python scripts/run_web_research_batch.py --db scratch/p65_replica_clean/clinic.db --limit 12 --daily-slice 25 --time-budget-seconds 1200`，完整保存 stdout（含 summary JSON）與 log 至 `scratch/p65_replica_clean/run.log`。
5. 實跑後必須確認：summary 的 `processed` > 0；副本的 faq_cache 出現新增列或 web_research_cache 有本次時間戳的紀錄。若 processed=0，停止並回報，不得填表。
6. 對帳表（逐頁）：日誌 faq_inserted、列數前後差、faq_provenance 首次來源數、touch_count>1 的 UPDATE 數，並給總數：sum(inserted)、sum(page_faq_delta)、最終列數差、provenance 總列數。
7. 若兩者不一致，逐列列出 faq_id 與來源頁。若一致，寫明一致。不得推測。
8. 正式庫不得寫入；確認正式庫 sha256 與執行前相同並寫入 SUMMARY。
9. 更新 65-03-SUMMARY.md「第三次返工」節，回報 wB:p1。SUMMARY 必須註明本次為乾淨副本實跑，並附 run.log 路徑。
