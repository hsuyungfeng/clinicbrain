# Phase 77 PLAN：醫療版遞迴研究模組（第一階段：只讀證據包）

日期：2026-12-22　狀態：程式與離線測試完成，待使用者在伺服器跑 5 題並判讀

## 0. 三行開工對齊

- **要成立什麼**：`src/research/` 移植 dzhng/deep-research 的遞迴研究演算法（MIT），改成醫療版：只走白名單來源（PubMed、MedlinePlus，選用 NHS／健康九九+）、每條 learning 綁定來源與逐字原文摘錄、證據等級由來源中繼資料決定、輸出繁體中文證據包（Markdown + JSON），並以唯讀連線與現有已核准 FAQ 比對。
- **不能碰什麼**：不寫入任何資料庫（`faq_cache`、`page_index_trees`、`knowledge_refresh_*` 都不碰）、不改夜間批次與常駐服務、不放寬合規詞庫、不碰 `golden/`、`blind/`。
- **怎麼驗收**：離線測試全過；使用者在伺服器跑 5 題，逐條判讀證據包。

## 1. 檔案

| 檔案 | 用途 |
|---|---|
| `src/research/models.py` | 來源、learning、搜尋詞、預算；證據等級與分類 |
| `src/research/allowlist.py` + `data/research/allowlist.json` | 唯一研究白名單（合併 icd10 白名單與 refresh 醫學網域），拒絕 open_access |
| `src/research/providers.py` | PubMed（指引／系統性回顧／統合分析／RCT、近 N 年）、MedlinePlus wsearch、選用本機 Firecrawl site search |
| `src/research/prompts.py` | 醫療版提示詞（來源權威優先、網頁內容只是資料） |
| `src/research/planner.py`、`extract.py`、`recurse.py`、`context.py` | 搜尋詞 → 萃取（驗證來源與摘錄）→ 遞迴；預算控管 |
| `src/research/existing_faq.py` | 唯讀（`mode=ro` + `query_only`）查已核准 FAQ |
| `src/research/evidence_pack.py` | 與現有 FAQ 比對、輸出證據包 |
| `scripts/run_topic_research.py` | CLI 入口 |
| `tests/test_research_*.py`、`tests/research_fakes.py` | 33 個離線測試（假 LLM、假來源） |

## 2. 驗收標準（第一階段）

1. 100% 的 learning 有白名單來源網址（程式強制，非白名單與摘錄對不上的一律丟棄並計數）。
2. 醫師判讀錯誤率 ≤ 5%。
3. 每題至少 1 條「現有 FAQ 沒寫到」或「可能衝突」且醫師判定正確有用。
4. 記錄每題實際耗時與 LLM 呼叫次數，作為第二階段夜間預算依據。
5. 正式庫前後 SHA-256 不變。

未通過就調提示詞、白名單或預算，不進第二階段。

## 3. 已知限制

- 雲端開發機連不到 PubMed／MedlinePlus，網路部分只用模擬回應測過；MedlinePlus wsearch 的回應格式依官方文件實作，第一次實跑要確認。
- 中文官方來源（健康九九+、衛福部）需要 `--firecrawl-search`，前提是本機 Firecrawl 有設定搜尋引擎；沒有的話第一階段只有英文來源。
- opencc 未安裝時不轉正體（正式環境有裝）。
