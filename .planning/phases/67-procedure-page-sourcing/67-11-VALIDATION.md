# Phase 67-11 唯讀實跑驗收報告 (`67-11-VALIDATION.md`)

- **日期**：2026-12-07
- **對象**：`https://ihealth.vghtc.gov.tw/media/758`（`official_web` 路徑，`conn=None` 唯讀實跑）
- **正式庫 `clinic.db` SHA-256**：`4473539f56cd3ab99c90a98b593306903f4b0a1735a3da5e357766952a96721f`（實跑前後完全一致，零寫入）
- **總體結論**：**PASS**（5 / 5 次達標，遠超「至少 4 / 5 次」門檻）

---

## 1. 連續 5 次獨立唯讀實跑紀錄

| 次數 | `finish_reason` | `completion_tokens` | `reasoning_len` | `content_len` | 可被 `_parse_faq_items` 解析 | `elapsed_seconds` | `faq_candidates` | `faq_accepted` | 拒絕代碼 | 單次判定 |
|---:|---|---:|---:|---:|---|---:|---:|---:|---|---|
| 1 | `stop` | 475 | 0 | 759 | 是 | 12.94 | 4 | 3 | `alignment` | PASS |
| 2 | `stop` | 429 | 0 | 686 | 是 | 8.29 | 1 | 1 | 無 | PASS |
| 3 | `stop` | 457 | 0 | 730 | 是 | 8.81 | 4 | 3 | `alignment` | PASS |
| 4 | `stop` | 475 | 0 | 774 | 是 | 9.12 | 4 | 3 | `alignment` | PASS |
| 5 | `stop` | 386 | 0 | 613 | 是 | 7.48 | 1 | 1 | 無 | PASS |

- **與 67-10 對比**：67-10 為 5 / 5 次 `finish_reason=length`、`completion_tokens=6144`、`reasoning_len=10,519–11,588`、`content_len=0`、`elapsed_seconds=208–235s`；本次修正後 5 / 5 次皆為 `finish_reason=stop`、`reasoning_len=0`、`content_len=613–774`、`elapsed_seconds=7.48–12.94s`。

---

## 2. 事前定義驗收門檻判定

- **門檻**：5 次中至少 4 次 `content_len > 0`、`finish_reason` 為 `stop`、且 `content` 可被 `_parse_faq_items` 解析；`reasoning_len` 應為 0 或遠小於 67-10 的 1 萬字元量級。
- **判定**：**5 / 5 次通過**（`PASS`）。

---

## 3. 產出 FAQ 品質人工抽樣檢查（醫療廣告風險與 D1 擬合觀察）

所有實跑皆為 `conn=None`（未入庫）。以下針對 5 次實跑產出的代表性 FAQ（涵蓋定義、症狀、照護、預防四類）逐筆人工檢查：

| 類別 / 問題 | 療效承諾 | 價格資訊 | 絕對化用語 | 檢查結果 |
|---|---|---|---|---|
| 什麼是扁桃腺炎？ | 無 | 無 | 無 | 通過（客觀衛教描述，含就醫提醒） |
| 扁桃腺炎有哪些常見症狀？ | 無 | 無 | 無 | 通過（客觀症狀列舉，含就醫提醒） |
| 扁桃腺炎平時該怎麼照顧／照護？ | 無 | 無 | 無 | 通過（飲食、休息、衛生習慣建議，含複診提醒） |
| 如何／怎麼預防扁桃腺炎？ | 無 | 無 | 無 | 通過（衛生與作息建議，含就醫提醒） |

- **D1 觀察**：4 題候選中每次有 1 題因 `alignment` 被拒（`faq_accepted` 為 1–3 筆），未見過度放行或違規內容；所有項目在醫師審核前不得入庫。
