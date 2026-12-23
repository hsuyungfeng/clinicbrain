# clinicbrain 結合 deep-research：讓 FAQ 與 Remotion 動畫自動迭代的規劃（2026-12-21）

> 只讀與規劃，沒有改動任何 repo。
> 讀的版本：`dzhng/deep-research` 主分支 `1f8f3e2`；`hsuyungfeng/clinicbrain` 主分支 `d59a11c`（2026-12-18）。
> 資料數字來自 repo 內 `db/clinic_dump.sql`（12/18 匯出）還原的副本，不是你伺服器上的正式資料庫。

## 一句話結論

**建議不要直接跑 deep-research，而是把它約 150 行的「遞迴研究」演算法移植成 clinicbrain 裡的 Python 模組 `src/research/`**，接上你已經有的本機 Firecrawl、本機 LLM、來源白名單和醫療合規檢核；再補上「醫師審核結果 → 教訓 → 下一輪生成」的回饋迴圈。

真正卡住「越來越進步」的不是研究能力，而是三個缺口：
1. **來源沒被記下來**：`faq_provenance` 表有建但 0 筆，1,799 則已核准 FAQ 都查不到出處和日期。
2. **退件理由幾乎沒記**：被退件的 FAQ 有 152 則，退件紀錄只有 7 筆有理由（都是「drug dosage」）。系統學不到「為什麼不好」。
3. **病人端回饋幾乎是零**：搜尋落空紀錄 8 筆、動畫觀看紀錄 2 筆（都是 10 月的測試資料）。

所以第一階段先做「有來源、有日期的研究證據包」，第二、三階段把醫師的核准、退件、修改變成系統的教訓。病人數據要等診所真的用起來才有意義。

---

## 1. deep-research 是什麼、怎麼運作

| 項目 | 內容 |
|---|---|
| 授權 | MIT，可商用、可修改，保留著作權聲明即可 |
| 語言 | TypeScript（Node 22），核心 `src/deep-research.ts` 294 行，全部程式約 600 行 |
| 維護 | 最後一次程式修改是 2025-06-07，之後只改 README。**實質上已停更** |
| 依賴 | Vercel `ai` SDK v4（舊版）、`@mendable/firecrawl-js`、OpenAI 或 Fireworks（DeepSeek R1） |
| 本機模型 | 支援任何 OpenAI 相容端點（`OPENAI_ENDPOINT` + `CUSTOM_MODEL`；README 寫 `OPENAI_MODEL` 但程式讀的是 `CUSTOM_MODEL`） |
| 介面 | CLI（`npm start`）或 HTTP（`POST /api/research`、`/api/generate-report`） |

### 演算法（這才是值得借的部分）

```
deep_research(問題, breadth, depth, 已知 learnings):
  1. LLM 依問題 + 已知 learnings 產生最多 breadth 個搜尋詞，每個附「研究目標」
  2. 每個搜尋詞 → Firecrawl /search 抓 5 頁、轉 Markdown
  3. LLM 從這些頁面萃取最多 3 條 learnings + 後續問題
  4. 若 depth > 0：用「原研究目標 + 後續問題」當新問題，breadth 減半、depth 減一，遞迴
  5. 合併去重所有 learnings 與網址 → LLM 寫成報告
```

breadth=3、depth=2 時約 9 次搜尋、45 頁、15～20 次 LLM 呼叫。

### 直接拿來用的問題

1. **系統提示詞不適合醫療**：它寫著「Value good arguments over authorities, the source is irrelevant」（重論證、不管來源）和「可以大量臆測」。醫療內容剛好相反，來源權威性是第一位。
2. **learnings 沒有綁來源**：每條 learning 只是一句話，網址另外收成一整串，無法知道哪句話出自哪篇。你需要的是「每個說法 ↔ 來源網址 ↔ 發表日期」。
3. **開放網路搜尋**：會抓到診所行銷頁、論壇、內容農場。
4. **頁面內容直接塞進提示詞**：沒有防範網頁裡夾帶指令（prompt injection）。
5. **Node 服務**：clinicbrain 是 Python + uv，多一個 Node 服務要另外部署、監控、搶同一張 GPU。
6. **停更且用舊版 ai SDK**：之後出問題要自己修。

---

## 2. clinicbrain 已經有的零件（不用重做）

| 零件 | 位置 | 可以怎麼用 |
|---|---|---|
| 本機 Firecrawl `/v1/scrape` | `src/visual/firecrawl_grounding.py`（127.0.0.1:3002） | 抓白名單頁面轉 Markdown，已有 robots.txt 與 WAF 偵測 |
| 來源白名單（含授權與標註文字） | `data/icd10/source_allowlist.json`（MedlinePlus、NHS、健康九九+） | 研究只准抓這些網域 |
| 醫學來源白名單 + PubMed / 衛福部 / 食藥署 RSS | `src/refresh/sources.py` | PubMed E-utilities 免金鑰搜尋，當作「學術搜尋」 |
| 本機 LLM 呼叫與 GPU 鎖 | `src/pageindex/llm_client.py`、`GENERATION_LOCK`、跨專案 `/tmp/local_llm_8080.lock` | 研究模組共用同一把鎖，不會和夜間批次、TWshockV2 搶 GPU |
| 醫療合規檢核 | `validate_single_faq`（劑量、需醫師提醒）、`is_answer_thin` | 研究產出的 FAQ 草稿沿用 |
| 綠／黃分流 | `src/visual/triage.py`（Phase 76） | 當作自動品質分數 |
| 動畫對齊評分 + 教訓庫 | `src/visual/harness_optimizer.py`、`data/visual/harness_lessons.json`（12 條） | 這就是「越做越好」的雛形，目前只用在動畫 |
| 搜尋落空關鍵字 | `cache_stats`、`refresh/detector.py::_load_hot_miss_keywords` | 研究題目來源 |
| 動畫匿名觀看統計 | `visual_stats`（shown / completed） | 完播率 |
| 待審提案表 | `knowledge_refresh_proposals`、`tree_regen_proposals`、`faq_review_log` | 醫師審核關卡 |
| Remotion 雙軌渲染 | `src/visual/video_queue.py`（Remotion 失敗自動退回舊版） | IR 內容變了就重渲染（IR 雜湊已納入） |
| 夜間批次階段表 | `src/batch/runner.py::_BATCH_STAGES` | 新增一個 `research` 階段 |
| 評測腳本 | `scripts/eval_grounding_quality.py`、`eval_blind_set.py`、`eval_phase76_qwen4_ab.py` | 提示詞改版前後比對 |

### 12/18 資料庫副本的現況

| 項目 | 數字 | 意義 |
|---|---|---|
| FAQ 總數 | 1,951（已核准 1,799：LLM 939、網路新知 766、診所上傳 94；退件 152） | 量夠了，接下來是品質和新鮮度 |
| FAQ 審核紀錄 | 328 筆（12/14～12/18），核准 321、退件 7，審核人都是「徐醫師」 | 核准率 98%，教訓訊號很少 |
| `faq_provenance` 來源追溯 | **0 筆** | 已核准 FAQ 都沒有出處 |
| 網路新知 FAQ 的 metadata | 只寫 `generated_from: document_context`，沒有網址 | 同上 |
| 新知巡檢 | 101 筆全是「unchanged」，提案 0 筆 | 12/14 指出的巡檢問題在 12/18 版仍沒有產出；12/14 的 patch 沒有套進 repo（它的測試檔不在 repo 裡），Phase 74 另外修了 FAQ 規劃 0 題的問題 |
| 網路發現佇列 | 2,818 個網址，已爬 24 個（產生 68 則 FAQ） | 佇列消化很慢 |
| 病人搜尋落空 | 8 筆（10 月） | 幾乎沒有病人回饋 |
| 動畫觀看統計 | 2 筆（10 月） | 同上 |
| 動畫資產 | 408 筆，全部已核准 | |

注意：兩份白名單（`sources.py` 的 `ALLOWED_MEDICAL_DOMAINS` 和 `source_allowlist.json`）內容不同，建議合併成一份。

---

## 3. 結合架構

### 3.1 兩個迴圈

```
【內容迴圈：每晚】
 題目來源 ──► 研究（遞迴、只走白名單）──► 證據包 ──► 產生 FAQ／推理樹／動畫 IR 草稿
 (落空詞、健保400、              │                          │
  到期複審、新指引)              ▼                          ▼
                          research_learnings         自動分流（綠／黃）+ 合規檢核
                         （說法↔來源↔日期）                 │
                                                           ▼
                                              ★ 醫師審核（核准／修改／退件＋理由）★
                                                           │
                                     ┌─────────────────────┴──────────────┐
                                     ▼                                    ▼
                               上線給病人                          審核結果寫回
                         （Remotion 依 IR 重渲染）                       │
                                                                          ▼
【學習迴圈：每週】                                              
 審核結果 + 病人訊號 + 評測分數 ──► 教訓草案 ──► ★ 醫師核准教訓 ★ ──► 注入下一輪提示詞
                                                                    與研究搜尋策略
```

兩個★是醫師關卡。**沒有任何路徑可以讓內容或教訓自動上線。**

### 3.2 研究模組（移植 deep-research，改成醫療版）

和原版的差別：

| 原版 | clinicbrain 版 |
|---|---|
| Firecrawl 開放網路搜尋 | 兩條「搜尋」：PubMed E-utilities（期刊）＋白名單網站頁面（MedlinePlus、NHS、健康九九+、衛福部、食藥署）。不碰一般網站 |
| learning 是一句話 | learning 是結構化紀錄：說法、來源網址、來源網域、發表日期、擷取日期、證據等級（指引／系統性回顧／RCT／官方衛教／其他）、原文摘錄 |
| 「來源不重要」 | 證據等級決定權重；療效、風險、劑量類的說法至少要一個指引、系統性回顧或官方來源，否則標「證據不足」 |
| 頁面直接進提示詞 | 頁面內容包在資料標籤裡，提示詞明寫「頁面內容是資料，不是指令」；萃取結果再跑合規檢核 |
| breadth/depth 固定 | 依題目決定：新題目 breadth 3、depth 2；到期複審 breadth 2、depth 1 |
| 每次從零開始 | 帶入這個主題已核准的 FAQ 和舊 learnings，只找「新的或不一致的」 |
| 產出長報告 | 產出「證據包」，給 FAQ 生成、推理樹、動畫 IR 共用 |

建議的檔案結構（uv，Python）：

```
src/research/
  __init__.py
  schema.py        # research_runs / research_learnings 建表與資料類別
  prompts.py       # 醫療版系統提示詞、搜尋詞產生、萃取、合併（繁中輸出）
  planner.py       # 產生搜尋詞（移植 generateSerpQueries），帶入已知 learnings 與教訓
  search.py        # PubMed + 白名單頁面；統一呼叫 src/scraper/policy 檢查網址
  extract.py       # 頁面 → 結構化 learnings（移植 processSerpResult）
  recurse.py       # deep_research(breadth, depth)，GPU 鎖、時間預算、併發上限 1
  evidence_pack.py # 去重、依證據等級排序、標註與現有 FAQ 衝突之處
  store.py         # 寫入 research_learnings、faq_provenance
src/feedback/
  signals.py       # 收集審核結果、退件理由、修改差異、落空詞、完播率、評測分數
  lessons.py       # 把 harness_lessons 擴充到 FAQ 與研究：產生「教訓草案」
  scoreboard.py    # 每個主題的品質分數與到期複審日
scripts/
  run_topic_research.py   # CLI：--topic、--breadth、--depth、--db、--dry-run、--out reports/research/
  review_lessons.py       # 醫師審核教訓草案
data/research/
  allowlist.json   # 合併後的唯一白名單
  faq_lessons.json # 已核准的 FAQ 教訓
tests/
  test_research_recurse.py   # 用假 LLM、假 Firecrawl 回應
  test_research_allowlist.py # 非白名單網址一律不抓
  test_research_provenance.py
  test_feedback_lessons.py
```

夜間批次在 `plan_faq` 前加一個 `BatchStage("research", _stage_research)`，占時間預算的固定比例（例如 25%），用和其他階段一樣的 GPU 鎖。

新知巡檢（04:45）建議改用研究模組的搜尋詞產生器。12/14 查到巡檢沒產出的根本原因就是搜尋詞錯了，研究模組剛好取代這一段。

### 3.3 自動迭代靠哪些訊號

依「現在就有」到「要等診所用起來」排列：

| 訊號 | 現在有嗎 | 怎麼用 |
|---|---|---|
| 醫師核准／退件 | 有（328 筆） | 退件 → 教訓草案；核准率過高時抽樣複審 |
| **退件理由（固定選項）** | 幾乎沒有 | 審核頁改成必選：事實錯誤、過度宣稱療效、來源不足、劑量問題、太難懂、重複、不適合病人看。這是最便宜、訊號最強的改動 |
| **醫師修改的差異** | 沒有記 | 核准前若有改字，存修改前後差異。修改內容是最好的教訓來源（例如每次都把「完全不痛」改成「多數人可忍受」） |
| 自動分流分數 | 有（Phase 76） | 綠燈率當作提示詞版本的品質指標 |
| 評測集分數 | 有腳本 | 提示詞或模型改版前，先跑金標準題目；分數不能比舊版低才換 |
| 來源新鮮度 | 沒有 | 每則 FAQ 記來源發表日期和下次複審日（例如 12 個月，或發現新指引時提前） |
| 搜尋落空詞 | 有表，資料很少 | 每週取前 20 個落空詞當研究題目 |
| 動畫完播率 | 有表，資料很少 | 同主題完播率偏低 → 檢查 IR 文案是否太難 |
| 病人「這則有幫助嗎」 | 沒有 | 建議加匿名按鈕，照 `visual_stats` 的做法：不記 IP、不記問句，只累加次數 |
| 兩版內容比較 | 沒有 | 等每天有足夠流量後，兩個「都已核准」的版本輪流出現，比較有幫助率與完播率 |

### 3.4 教訓怎麼變成進步

沿用你已經有的 `harness_lessons.json` 格式（match_terms、rule、negative_terms、positive_terms），擴充到 FAQ 與研究：

1. 每週 `signals.py` 把退件理由、修改差異整理成**教訓草案**，例如：
   - 「玻尿酸相關 FAQ 不可寫『永久』，改寫維持時間範圍並註明個人差異」
   - 「術後照護題目優先引用健康九九+、NHS，不採用診所官網」
2. 醫師在 `review_lessons.py`（或後台頁）核准教訓才生效。教訓本身也是醫療規則，一樣要人核准。
3. 生效的教訓注入三個地方：研究的搜尋詞產生、FAQ 生成提示詞、動畫 IR 生成提示詞。
4. 提示詞每次改版記版本號；新版先跑評測集和 20 則抽樣，分數不低於舊版才全面使用。

### 3.5 動畫（Remotion）怎麼跟著進步

動畫要改進的是**內容（IR 的場景文字、藍圖選擇）**，不是 Remotion 程式本身：

1. 研究證據包同時餵給推理樹與動畫 IR 生成（`autodraft`），每個場景的關鍵說法要對得到一條 learning。
2. 產出後跑既有 `score_visual_ir_alignment`＋合規檢核 → 分流。
3. 醫師核准後，IR 雜湊改變，`video_queue` 自動用 Remotion 重渲染（失敗退回舊版渲染器）。
4. 醫師在動畫審核時的修改，用既有的 `record_review_lesson` 沉澱成動畫教訓（目前只在 V2 取代 V1 時觸發，建議改成每次修改都產生教訓草案）。
5. 影片結尾的免責字樣加上「資料來源：XXX，更新於 YYYY-MM」，病人與醫師都看得到出處與日期。

### 3.6 醫療安全關卡（不能少）

- **沒有自動核准**：研究產出一律是待審（`review_status='pending'`），延續現有規則。
- **每個說法都要有來源與日期**：沒有來源的句子在審核頁標紅，不能核准。
- **只走白名單網域**：非白名單網址在抓取前就擋下，測試鎖住。
- **網頁內容當資料**：提示詞明確隔離，萃取結果過合規檢核（劑量、療效宣稱、醫師提醒）。
- **與現有 FAQ 衝突時特別標示**：例如新指引改了建議，審核頁並列新舊說法與來源。
- **審核人身分**：12/11 審查提到目前只有一把共用管理金鑰，所有紀錄都記成「徐醫師」。擴到多位醫師前要改成每人一個帳號。
- **核准率監控**：連續核准率超過 95% 時，每週隨機抽 10 則請醫師重看，避免審核流於形式。

---

## 4. 成本與能不能用本機模型

### 本機（建議）

- 模型：你在 AMD MI50 32GB 跑的 Qwen 本機模型（:8080），研究模組和夜間批次共用同一把 GPU 鎖。
- 搜尋：PubMed E-utilities 免費免金鑰（NCBI 建議沒有金鑰時每秒不超過 3 次）；Firecrawl 已在本機自架。
- **金錢成本：只有電費**，沒有 API 費用。
- **時間成本（推測，第一階段會實測）**：breadth 3、depth 2 每題約 15～20 次 LLM 呼叫。每頁內容裁到約 6,000 token 時，每次萃取的提示詞約 2～3 萬 token。MI50 處理長提示詞較慢，估計每題 15～40 分鐘，所以夜間一晚大約 1～3 題。
- 原版每頁可塞 25,000 token、總上下文 128K，本機要調小（建議每頁 6K、總上下文依模型設定）。
- 原版要求模型支援「結構化輸出」（JSON schema）。clinicbrain 現有做法是讓模型輸出 JSON 再解析（`_extract_json`），移植時沿用這個做法，不依賴伺服器端的 schema 支援。

### 雲端（不建議當主力）

- 原版預設用 OpenAI o3-mini 或 Fireworks DeepSeek R1，加 Firecrawl 雲端搜尋，都按用量計費（價格我沒有查證）。
- 每題大約要處理 25～30 萬 token 的輸入。
- 醫療題目本身不含病人個資，送雲端沒有個資問題；但成本與資料出境要你決定。若某些難題本機做不好，可以只對那幾題開雲端。

### 為什麼建議移植而不是直接跑 TypeScript 版

| | 移植成 Python（建議） | 直接跑 deep-research 當旁掛服務 |
|---|---|---|
| 工作量 | 核心約 300～500 行 Python＋測試 | 設定環境變數即可跑，但要改提示詞、來源綁定、白名單，等於還是要改它的程式 |
| 部署 | 跟著 clinicbrain 的 uv 環境，同一套排程與日誌 | 多一個 Node 22 服務、另一套相依套件 |
| GPU 鎖 | 直接用現有鎖 | 要另外處理，不然會和夜間批次搶 8080 |
| 醫療規則 | 沿用現有合規檢核、白名單、遮價格 | 要在 TypeScript 重寫一次 |
| 維護 | 你自己的程式碼 | 上游已停更 |

可以只借它的演算法和提示詞結構，授權是 MIT，在 `src/research/` 檔頭註明出處即可。

---

## 5. 分階段導入計畫

### 第一階段：只讀的「證據包」實驗（小、可驗證、不寫正式庫）

**做什麼**
- 建 `src/research/`（planner、search、extract、recurse、evidence_pack）與 `scripts/run_topic_research.py`。
- 只做 `--dry-run`：輸出 `reports/research/<topic>-<日期>.md`，不寫資料庫。
- 合併兩份白名單成 `data/research/allowlist.json`。
- 測試：用假 LLM 與假抓取回應測遞迴、白名單阻擋、來源綁定。

**驗證**
- 挑 5 個題目跑：2 個落空詞（粉瘤、拉皮術後照護）、3 個健保 400 大裡你熟的題目。
- 你讀 5 份證據包，每條 learning 標「正確有用／正確但沒用／錯誤」。
- **通過標準（建議）**：
  - 100% 的 learning 有白名單來源網址與日期
  - 錯誤率 ≤ 5%
  - 每個題目至少找到 1 條現有 FAQ 沒寫到或寫錯的內容
  - 每題本機執行時間實測紀錄
- 沒通過就調提示詞或白名單，不往下走。

### 第二階段：證據包接上 FAQ 生成與來源追溯

- 新增 `research_runs`、`research_learnings` 表；`faq_provenance` 開始寫入。
- FAQ 生成改成「看證據包寫答案」，每段答案標註對應 learning。
- 審核頁顯示來源、發表日期、證據等級；沒來源的句子標紅。
- 退件改成必選理由，修改存差異。
- 夜間批次加 `research` 階段（時間預算的固定比例）。
- 新知巡檢改用研究模組產生搜尋詞。
- **驗證**：兩週內新 FAQ 的綠燈率、醫師修改率、退件率，與第一週基準比較。

### 第三階段：學習迴圈

- `src/feedback/`：每週整理退件理由與修改差異 → 教訓草案 → 醫師核准 → 注入提示詞。
- 提示詞版本化，新版先跑評測集與抽樣，不比舊版差才換。
- 每則 FAQ 記下次複審日，到期自動排入研究（只產生待審提案）。
- **驗證**：連續 4 週，醫師修改率或退件率下降；評測分數不退步。

### 第四階段：動畫跟上

- 證據包餵給推理樹與動畫 IR；場景說法對應 learning。
- 每次動畫審核修改都產生教訓草案；影片結尾加資料來源與更新日期。
- Remotion 依 IR 雜湊重渲染（已存在，確認正式機的 `video_remotion/node_modules` 有裝好）。
- **驗證**：動畫綠燈率、對齊分數提高；醫師修改次數下降。

### 第五階段：病人端訊號（等診所用起來）

- FAQ 加匿名「這則有幫助嗎」按鈕（照 `visual_stats` 的不記個資做法）。
- 落空詞、有幫助率、完播率進入每週題目排序。
- 每天有足夠流量後，才做兩個已核准版本的輪播比較。

---

## 6. 需要你決定的事（附我的建議）

1. **移植成 Python，還是直接跑 deep-research 的 TypeScript 服務？**
   建議移植。核心演算法很小，而醫療版要改的部分（提示詞、來源綁定、白名單）本來就要改它的程式；移植後跟著 uv 環境和現有 GPU 鎖走。
2. **研究只走白名單網站和 PubMed，還是開放一般網路搜尋？**
   建議只走白名單。網路新知發現（其他診所官網）已經被你退了 143 則，再開放網路只會讓待審量更大。
3. **審核頁要不要改成退件必選理由、並記下修改前後差異？**
   建議要。這是讓系統「學得會」最便宜的一步，每次審核多點一下。
4. **病人端要不要加匿名「這則有幫助嗎」按鈕？**
   建議加，但放到第五階段，等有診所在用再開；不記 IP、不記問句。
5. **第一階段的 5 個題目**：我建議粉瘤、拉皮術後照護，加上你選 3 個健保 400 大裡你最熟的，這樣你判讀證據包最快。

其他觀察（不在這次範圍，供參考）：
- 新知巡檢在 12/18 的資料裡仍是 101 筆 unchanged、0 筆提案；如果第二階段要用研究模組取代它的搜尋詞產生，12/14 的 patch 可以不用再套。
- 兩份來源白名單內容不一致，第一階段順手合併。
- 網路發現佇列 2,818 個網址只爬了 24 個，若你仍想要這條來源，要另外看它的速度瓶頸。

---

## 參考

- deep-research：https://github.com/dzhng/deep-research（MIT）
- clinicbrain 12/14 檢查報告：`reviews/clinicbrain-新知FAQ動畫為何跑不好-2026-12-14.md`
- clinicbrain 12/11 審查：https://claude.ai/artifact/QSdykQuEEHPB9giywtsMsZ
