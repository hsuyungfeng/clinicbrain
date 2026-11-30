# 62-PLANCHECK：Phase 62 計畫審查報告（Track A + Track B）

- **審查對象**：`62-PLAN.md`（Claude 定稿：nhi 與醫美衛教全量內容接地）
- **參考依據**：`62-CONTEXT.md`、`62-PRECHECK.md`、`62-PRECHECK-medispa.md`
- **審查者**：agy（Plan Checker）｜**日期**：2026-11-30
- **結論**：**`PASS`**（無阻斷項 `B#`，可依計畫經使用者授權後進入執行；附 4 項執行優化建議 `D1`–`D4`）

---

## 1. 逐項審查檢核

| 審查構面 | 檢核結果 | 說明 |
| :--- | :--- | :--- |
| **範圍與數量一致性** | **通過** | Track A（232+31+51 = 314 支 `nhi-*`，Pilot 10 支 `--resume` 跳過）與 Track B（77 支醫美／外科，Tier 1 ~16 + Tier 2 ~18 + Tier 3 ~43）與兩份 PRECHECK 完全一致。 |
| **任務拆解（T1–T7）** | **通過** | T1→T2/T3→T4→T5→T6→T7 依賴清晰、無互相衝突；Tier 3 僅於 T1 標記 `no_source_medispa` 略過，不硬抓無關網頁。 |
| **擴白名單安全性（T2）** | **通過** | 僅為 `www.nhs.uk` 增列 `/tests-and-treatments/cosmetic-procedures/`（同屬英國 NHS 官方 OGL v3.0 授權），不動既有條目，且先做 HTTP 200 驗證、404 轉標 `no_source`。 |
| **醫美合規閘（T3）** | **通過** | `medispa_safety_gate` 完整納入台灣《醫療法》§85/§86 五類擋關（誇大／最高級、促銷價格、保證結果、外泌體／PDRN 適應症降階、強制正向風險與個體差異揭露）。 |
| **分批／續跑／失敗隔離（T4–T5）** | **通過** | 每批 40 支、`_checkpoint.json` 逐支即時 flush、`--resume` 跳過已完成、單支失敗不中斷、整批失敗率 >20% 即停下回報，可穩定落地。 |
| **估時合理性** | **通過** | 以 Phase 61 實測 ~105s/支計算：Track A（扣 Pilot 後 ~174–202 支）約 5.1–5.9 小時（5 批 × 40 支）；Track B Tier 1+2（~34 支）約 1 小時（1 批），合計 ~6–7 小時，非尖峰分批執行合理可行。 |
| **紅線與驗收條件** | **通過** | 正式 `clinic.db`/`rag.db`/`golden/`/`blind/`/兩份 manifest 全程唯讀（SHA-256 校驗）、不改 `edu_json` 本體、不重算影片、不自動入庫、不 push；雙組預審索引（nhi 一次預審 vs 醫美較嚴審核）符合使用者治理決策。 |

---

## 2. 阻斷項（Blockers）

- **無（0 項）**。

---

## 3. 討論與執行建議（Discussions，非阻斷）

- **D1（T7 單元測試建議前置至 T5 分批前執行）**：
  - 計畫 §4 順序為 `T4 → T5 → T6 → T7`，建議於 **T4 完成後即先寫並跑通 T7（全 mock 單元測試）**，確認 `medispa_safety_gate`、`_checkpoint.json`、`--resume` 與單支失敗隔離均無 bug 後再啟動耗時 ~6 小時的 T5 分批實跑（T6 報告測試可於 T6 後補跑）。
- **D2（醫美 Prompt 同步納入正向風險揭露與獨立模組位置）**：
  - `medispa_safety_gate` 規則 (5) 為「強制正向揭露（個人體質差異＋術後紅腫／瘀青／併發症風險＋專科醫師評估）」，建議於 Track B 的 grounded prompt 中明文要求 LLM 輸出該類表述，避免 35B 模型因未提示而連續 3 次 `safety_fail`。
  - 建議將 `medispa_safety_gate` 實作於獨立模組（例如 `src/visual/medispa_safety.py`），不直接改動既有的 `src/visual/edu_generator.py`，降低對既有測試的回歸風險。
- **D3（Track B 雙診所同 `source_url` 抓取快取）**：
  - Track B 含多組凡登／緻妍雙診所同療程 slug（共用同一 NHS URL），建議批次執行器在執行期間對同一 `source_url` 快取已抓取的 `markdown` 與 `provenance`，減少重複對 Firecrawl `:3002` 與遠端網站的請求。
- **D4（啟動 T5 前核對既有工作區與 `_nhi_edu_candidates/` 狀態）**：
  - 確認既有 `data/icd10/_nhi_edu_candidates/` 內已完成檔案與 `git status`，確保新舊批次無檔案衝突，且重跑 `--resume` 確實為 0 重複寫入。
