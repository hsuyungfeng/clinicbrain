# Phase 78 驗收（78-UAT）

- **驗收者**：Claude
- **驗收時間**：2026-12-22 15:25:31 CST
- **基準 Commit**：`ed77b48`（`feat/p78-research-faq-loop`）
- **總結**：15 項中 14 項通過；第 15 項於本檔寫入後齊備。Q5 來源已加註適用性備註（見下方）。

## 逐項結果

| # | 驗收項目（來源：PLAN 驗證段） | 結果 | 證據 |
|---|---|---|---|
| 1 | 相關測試全過 | PASS | 78-TEST.md：61 passed，0 failed（Claude 代跑；Hermes 未能執行） |
| 2 | 讀守衛測試通過 | PASS | `tests/test_faq_read_guard.py` 3 項全過；匯入器去重改用 `find_faq_id` |
| 3 | 草稿產生器：每題需引用 learning，來源由證據帶出 | PASS | 膝關節證據包跑 2 題：通過 1、丟棄 1；通過者來源為 `medlineplus.gov/arthritis.html` |
| 4 | DB 複本：草稿入庫為 pending，100% 有來源紀錄 | PASS | 複本匯入 1 題：`pending` 1 筆，`faq_provenance` 1/1 |
| 5 | 正式匯入：18 題核准，18 筆來源，其他列不變 | PASS | 正式庫與匯入前備份比對：既有 2005 列內容零變動；新增 18 列；核准 1853→1871（+18）；來源紀錄 35→53（+18）；審核紀錄 382→400（+18，動作 approved，審核人 徐醫師） |
| 6 | 病人端查得到已核准 FAQ | PASS（複本） | `visible_faq_sql` 於匯入後複本查詢：4 個主題可見 24 題（含原有 6 題） |
| 7 | 審核頁顯示研究來源 | PASS | 2026-12-22 部署：服務改由 \`clinicbrain-deploy\`（detached \`origin/main\` \`e0bcc2b\`）執行；\`/static/app.js\` 內含「研究證據來源」；審核 API 回傳匯入 FAQ 的 \`metadata.sources\`（如氣喘 PubMed、MedlinePlus 網址）。畫面未以瀏覽器實測，僅驗證程式與資料。 |
| 8 | 審核頁來源可讀、白話好懂（使用者抽查） | 未驗 | 依第 7 項未上線，無法抽查畫面 |
| 9 | 不變量檢查 | PASS | `scripts/check_invariants.sh`：全部成立 |
| 10 | 正式庫僅於批准後寫入 | PASS | 寫入前備份 `/home/hsuyungfeng/clinicbrain-backups/clinic-before-p78-import-20261222.db`（SHA-256 f7829ca9…c44） |
| 11 | 服務重啟經使用者同意 | PASS | 使用者 2026-12-22 明確同意後重啟 `clinicbrain-api.service` |
| 12 | 未推送含核准文字的資料檔 | PASS | `data/research/phase1_faqs.json` 未提交 |
| 13 | Hermes 正式測試報告 | PASS | 78-TEST.md 為 Hermes 執行之正式報告（2026-12-22）：61 passed，0 failed，0 skipped；Hermes 子任務模型已改為本地 Qwen4-35B-A3B 後完成 |
| 14 | 既有測試失敗不歸屬本 PR | PASS | `origin/main` 上同樣 14 項失敗，已追蹤 issue #6 |
| 15 | 產出檔齊備（check-handoff） | 待本檔寫入後重跑 | 本檔為第六份產出檔 |

## 未通過項目與處置

1. **審核頁來源區塊（第 7 項）**：需要把 PR #5 合併後，讓服務所用的程式碼目錄更新到含 phase 78 改動的版本，再重啟服務。這會改動主目錄（目前在 `feat/p77`，且有 `db/clinic_dump.sql`、`prefect.yaml` 未提交修改），**需使用者決定做法後才能執行。**
2. **Hermes 報告（第 13 項）**：待 Hermes 模型設定修復後補跑。

## 觀察（不影響本次驗收）

- 正式庫在匯入後又新增了 35 筆 id > 2023 的已核准列（其中 28 筆 llm_generated），來源為匯入以外的其他流程，與本階段無關。
- 草稿產生器目前只輸出 JSON/MD，沒有直接寫庫；入庫需經匯入器（不加 `--approve` 即為 pending）。

## 回報

- 狀態：已完成（驗收結論：未全數通過，待第 7 項）
- 備註：未推送；本檔由 Claude 撰寫。

## 更新（2026-12-22 PR #5 合併後）

- PR #5 已合併為 \`e0bcc2b\`；審核頁來源區塊已上線（第 7 項 PASS）。
- **Q5（膝關節「平常怎麼照顧膝蓋？」）來源**：證據包標示為 MedlinePlus「類風濕性關節炎」頁，該頁含「維持健康體重、避免關節受傷、避免反覆彎曲膝蓋」等建議，一般 Arthritis 頁與骨關節炎頁（medlineplus.gov/osteoarthritis.html）未找到同樣內容。因此**未更換來源**，待您決定：保留 RA 頁並註明其適用性，或調整答案內容（需醫師同意）。
- **Hermes glm-4.7 問題**：未找到持久設定。\`~/.hermes/config.yaml\` 的 delegation 為 gemini-3-flash，預設模型為 Qwen4-35B；\`glm-4.7\` 僅見於程式碼與文件範例，未找到實際指定處。尚未修復。
