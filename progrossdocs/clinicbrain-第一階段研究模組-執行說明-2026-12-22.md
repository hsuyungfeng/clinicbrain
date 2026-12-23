# clinicbrain 第一階段：研究模組與 5 題證據包執行說明（2026-12-22）

## 這次做了什麼

- 在 clinicbrain 新增 `src/research/`：把 deep-research 的遞迴研究演算法改寫成 Python 醫療版（MIT 授權聲明在 `src/research/NOTICE-deep-research.txt`）。
- 新增指令 `scripts/run_topic_research.py`：對一個主題做研究，輸出「證據包」（Markdown 給你判讀、JSON 給第二階段用）到 `reports/research/`。
- **完全不寫入資料庫**：只用唯讀連線查現有已核准 FAQ 做比對；測試也用文字掃描鎖住，不能出現寫入程式碼。
- 修正檔：`clinicbrain-第一階段研究模組-2026-12-22.patch`（一個 commit，新增 21 個檔案，不改任何既有檔案），以主分支 `d59a11c` 為基礎，已確認可乾淨套用。
- 33 個離線測試全過（假 LLM、假來源，不連網）。

## 研究流程

```
主題（例：粉瘤）
 └─ 本機 LLM 產生 3 組英文／中文搜尋詞
     └─ 每組：PubMed（只取臨床指引、系統性回顧、統合分析、隨機對照試驗，近 5 年）
             + MedlinePlus 健康主題
         └─ 本機 LLM 萃取研究發現，每條都要：
              ・指定是哪個來源說的
              ・逐字複製原文摘錄（程式會回原文比對，對不上就丟掉）
         └─ 依後續問題往下一層（廣度減半）
 └─ 最後和現有已核准 FAQ 比對：沒寫到／一致／可能衝突，並建議新問題
```

自動加上的旗標：
- 療效、風險、劑量類說法，卻只有一般文獻回顧或單篇研究支持 →「證據等級不足」
- 含劑量或用藥頻率 →「需特別確認」
- 來源沒有發表日期
- 含保證療效用語或政治立場用語

預設預算（每題）：LLM 最多 24 次、來源最多 30 個、最多 45 分鐘，任何一項用完就停並在報告註明。

## 在你的伺服器上執行

> 路徑以 `~/DevSoft/clinicbrain` 為例；如果你的專案在 `~/Desktop/clinicbrain`，請換成那裡。
> 建議白天跑，避開 02:30～05:00 的夜間批次（研究模組會和夜間批次共用同一把 GPU 鎖，但會互相等待）。

### 1. 套用修正並跑測試

```bash
cd ~/DevSoft/clinicbrain
git switch main && git pull
git switch -c feat/p77-research-evidence-pack
git am ~/Downloads/clinicbrain-第一階段研究模組-2026-12-22.patch   # 路徑改成你存放的位置
.venv/bin/python -m pytest -q tests/test_research_engine.py tests/test_research_providers.py tests/test_research_cli.py
```

預期：33 passed。這次只新增檔案，不動到 API 用到的既有模組，所以**不需要重啟 clinicbrain-api**。

### 2. 確認伺服器連得到兩個來源

```bash
curl -s "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term=epidermoid+cyst&retmax=1&retmode=json" | head -c 200; echo
curl -s "https://wsearch.nlm.nih.gov/ws/query?db=healthTopics&term=cyst&retmax=1" | head -c 300; echo
```

第一行要看到 `esearchresult`，第二行要看到 `<nlmSearchResult>`。

### 3. 先用小預算跑 1 題試水溫

```bash
sha256sum clinic.db                       # 記下來，最後比對
cp clinic.db /tmp/clinic_research.db      # 用複本比對 FAQ
.venv/bin/python scripts/run_topic_research.py \
  --topic 粉瘤 --topic-en "epidermoid cyst" --keywords 表皮囊腫 皮脂腺囊腫 \
  --db /tmp/clinic_research.db --breadth 2 --depth 1
```

畫面會印出每一層的搜尋詞、每組找到幾個來源、萃取幾條，最後印出報告路徑和耗時。

### 4. 跑完整 5 題

```bash
cp data/research/phase1_topics.example.json data/research/phase1_topics.json
# 編輯 phase1_topics.json：後三題換成你選的健保 400 大題目，topic_en 盡量填英文病名
.venv/bin/python scripts/run_topic_research.py \
  --topics-file data/research/phase1_topics.json --db /tmp/clinic_research.db
sha256sum clinic.db                       # 應與步驟 3 相同
```

### 5.（選用）加中文官方來源

如果你的本機 Firecrawl 有設定搜尋引擎，可以加 `--firecrawl-search`，會用 `site:` 限定搜尋 NHS 與健康九九+。先確認：

```bash
curl -s -X POST http://127.0.0.1:3002/v1/search -H 'Content-Type: application/json' \
  -d '{"query":"site:health99.hpa.gov.tw 粉瘤","limit":1}' | head -c 300; echo
```

有回傳 `"success":true` 和結果才加這個參數。沒有的話第一階段先只用英文來源。

## 怎麼判讀

打開 `reports/research/*.md`，每條研究發現下面有：

- 來源（標題、網域、證據等級、發表日期）和原文摘錄，可以點進去核對
- 與現有 FAQ 的比對結果；「可能衝突」的會集中在報告最前面
- 判讀欄：☐ 正確有用　☐ 正確但沒用　☐ 錯誤

判讀完，把這幾個數字告訴我就好（或直接把 5 份 .md 傳給我）：

1. 每題的條數、正確有用、正確但沒用、錯誤各幾條
2. 每題耗時（畫面最後「全部完成」那幾行）
3. 你覺得哪些搜尋詞或來源明顯不對

## 通過標準（建議）

| 項目 | 門檻 |
|---|---|
| 每條都有白名單來源與摘錄 | 100%（程式強制） |
| 錯誤率 | ≤ 5% |
| 每題至少一條「現有 FAQ 沒寫到或寫錯」且正確有用 | 5 題都要 |
| 正式庫 SHA-256 | 前後相同 |

通過後進第二階段（證據包接上 FAQ 生成、寫入來源追溯、退件必選理由）；沒通過就先調提示詞、白名單或預算。

## 還沒驗證的部分

- 雲端開發機連不到 PubMed 和 MedlinePlus，網路回應只用模擬資料測過。MedlinePlus wsearch 的回應格式是依官方說明實作，第一次實跑如果 MedlinePlus 一直是 0 個來源，把畫面輸出貼給我。
- 本機 Qwen 每題要跑多久還沒實測；第一階段的目的之一就是量這個。
- 我在 12/18 的資料庫副本看到：「粉瘤」相關的已核准 FAQ 掛在 `doc-Lipoma`（脂肪瘤）主題下，而粉瘤是表皮囊腫，不是脂肪瘤。跑粉瘤這題時可以順便看比對結果有沒有抓到。
