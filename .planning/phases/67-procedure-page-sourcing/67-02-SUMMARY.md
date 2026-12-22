# Phase 67-02 Summary (`67-02-SUMMARY.md`)

日期：2026-12-07  
執行者：agy（Executor）  
計畫：`67-02-PLAN.md`（DeepSeek 搜尋 API 端到端試跑）

## 1. 選題依據

- `W003 急性扁桃腺炎`（`data/nhi_primary_care_200.json`，正式庫 `faq_cache` 命中數 `0`）。

## 2. DeepSeek 搜尋與端到端試跑結果（`scratch/p67_pilot/clinic.db`）

- **DeepSeek 搜尋呼叫次數**：`1` 次（`calls_today_before: 0` → `calls_today_after: 1`，每日上限 20）。
- **返回網址（10 筆，全數為 `*.gov.tw`，`rejected_non_gov: []`）**：
  1. `https://ihealth.vghtc.gov.tw/media/758#1`（採用）
  2. `https://www.tph.mohw.gov.tw/public/hygiene/dfc8d66bac8df939482244017635368a.pdf#1#1#1`
  3. `https://org.vghks.gov.tw/ent/News_Content.aspx?n=50409B82F24F1F1B&sms=4754099EEB336605&s=AE0CD25CAC4CB572`
  4. `https://www.vghtc.gov.tw/News_Content/1869/5358#1`
  5. `https://health99.hpa.gov.tw/media/public/pdf/21470.pdf#1#2#1`
  6. `https://www.aftygh.gov.tw/healthy/%e6%89%81%e6%a1%83%e8%85%ba%e7%82%8e%e5%8f%8a%e6%89%81%e6%a1%83%e8%85%ba%e5%88%87%e9%99%a4%e6%b3%a8%e6%84%8f%e4%ba%8b%e9%a0%85/#U`
  7. `https://w99.vghtpe.gov.tw/ped/Fpage.action?muid=13820&fid=12741`
  8. `https://health.ntuh.gov.tw/health/NTUH_e_Net/NTUH_e_Net_no113/%E6%B7%BA%E8%AB%87%E5%B0%8F%E5%85%92%E6%80%A5%E6%80%A7%E5%92%BD%E5%96%89%E7%82%8E.pdf#1#1#1`
  9. `https://epaper.ntuh.gov.tw/health/201504/pdf/%e6%b7%ba%e8%ab%87%e5%b0%8f%e5%85%92%e6%80%a5%E6%80%a7%E5%92%bd%e5%96%89%e7%82%8e.pdf#1#1#1`
  10. `https://judgment.judicial.gov.tw/FILES/PCEV/114%2c%e6%9d%bf%e4%bf%9d%e9%9a%aa%e5%b0%8f%2c6%2c20260430%2c1.pdf#4#4#4`
- **`robots.txt` 檢查**：`https://ihealth.vghtc.gov.tw/media/758#1` → `robots_allowed: True`。
- **提煉與寫入結果**：`faq_candidates: 8`, `faq_accepted: 0`, `faq_written: (0, 0, 0)`, `errors: []`（8 筆候選未通過合規/品質閘門，故未寫入 `faq_cache`）。

## 3. 正式庫保護與 Commit

- 正式庫 `clinic.db` SHA-256 維持 `4473539f56cd3ab99c90a98b593306903f4b0a1735a3da5e357766952a96721f`（零寫入）。
- `src/scraper/official_edu.py` 已新增 `deepseek_search()`（未含任何金鑰）。

## 回報

已覆寫 `67-02-SUMMARY.md` 並將回報 Claude（pane `wB:p1`）。
