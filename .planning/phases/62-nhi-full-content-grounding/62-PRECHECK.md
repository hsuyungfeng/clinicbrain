# 62-PRECHECK：Phase 62 nhi 全量內容接地可行性實測報告

- **工作目錄**：`/home/hsuyungfeng/DevSoft/clinicbrain`
- **實測者**：agy｜**日期**：2026-11-30
- **紅線遵守**：全程唯讀盤點、僅抓取 1 次 NHS `/conditions/` A-Z 總索引頁與健康檢查；未做全量抓取、未修改程式、未寫 `clinic.db`、未碰 `golden/` 與 manifest 真值。

---

## 1. 實際範圍清點（校正 400 支基數）

實測 `clinic.db(?mode=ro)` 與兩份 manifest 發現：
- `visual_assets` 中 `topic_key LIKE 'nhi-%'` 總計 **314 筆**（全數已有 `edu_json`）。
- `nhi400_manifest.json`（200 筆）：**200/200 筆**皆在 `visual_assets`，分為：
  - 西醫次專科：**120 筆**
  - 中醫辨證／傷科（`nhi-c*`）：**50 筆**（`中醫臟腑氣血與內科調理` 21 + `中醫骨傷針灸與神經專科` 15 + `婦兒專科、男女調治與腫瘤輔助` 14）
  - 進階牙科（`nhi-d*`）：**30 筆**（`進階牙周、黏膜與顎面外科` 12 + `齒顎矯正、發育與進階贗復` 10 + `牙體硬組織與顯微牙髓` 8）
- `nhi200_v2_manifest.json`（200 筆，去重 189 筆）：其中 **88 筆為醫美／外科療程**（非 `nhi-*`，如 `tree-laser-skin-resurfacing`、`autologous-fat-grafting`）；實際屬於 `nhi-*` 且在 `visual_assets` 內者為 **111 筆**（均為西醫常見疾病）。
- 另有 **3 筆** `nhi-*` 存在於 `visual_assets` 但未列於上述兩份 manifest。
- Phase 61 Pilot 已完成 **10 筆**（`data/icd10/_nhi_edu_candidates/*.json`）→ **實際剩餘待評估 `nhi-*` 為 304 筆**（非 390 筆，因 88 筆為醫美療程）。

---

## 2. 關鍵點 1：權威來源覆蓋率估計（抽樣＋NHS A-Z 索引實測）

- 單次唯讀讀取 `https://www.nhs.uk/conditions/` A-Z 索引確認：NHS 全站共提供 **640 個** `/conditions/<slug>/` 疾病頁（全數落於 `source_allowlist.json` 已放行前綴，UK OGL 授權）。
- 跨科抽樣 20 筆（西醫 10 + 牙科 5 + 中醫 5）評估結果：

| 類別 | `visual_assets` 筆數 | 預估可權威接地率 | 預估可接地數 | 預估需備援／略過數 | 說明 |
| :--- | ---: | :--- | ---: | ---: | :--- |
| 西醫常見病＋專科（`nhi200_v2` 111 + `nhi400` 120 + 其他 3） | 234 | ~75%–85% | ~175–200 | ~34–59 | 多數可對應 NHS `/conditions/` 或 MedlinePlus 主題頁；少數次專科細項可對應大類或標 `no_source` |
| 進階牙科（`nhi-d*`） | 30 | ~30%–40% | ~9–12 | ~18–21 | 顯微牙髓／根管鈣化等次專科在 NHS 無對應細項頁 |
| 中醫辨證／傷科（`nhi-c*`） | 50 | ~0% | 0 | **50** | NHS／MedlinePlus 無中醫辨證與傷科手法專頁；**建議直接標 `no_source_tcm` 略過**，勿硬套西醫原文 |
| **合計（含 Pilot 10 支）** | **314** | **~59%–68%** | **~184–212** | **~102–130** | 扣 Pilot 10 支後，實際需執行接地約 **174–202 支** |

---

## 3. 關鍵點 2：Firecrawl `:3002` 現況、限速與 robots

- **服務健康實測**：`http://127.0.0.1:3002/` → **HTTP 200**（`Firecrawl API` 在線正常）；`http://127.0.0.1:8080/health` → **HTTP 200**（`{"status":"ok"}`）。
- **限速與 robots**：`src/visual/firecrawl_grounding.py` 已強制走 `source_allowlist.json` + `robots.txt` + `crawl_delay_seconds`（`www.nhs.uk` 0.5s、`medlineplus.gov` 0.5s、`health99.hpa.gov.tw` 1.0s）與 `bot_challenge` 偵測。
- **負載評估**：單頁 Firecrawl scrape 耗時約 2–4 秒，且每抓 1 頁後會進入本地 LLM 推論（~100 秒），天然形成 >100 秒的請求間隔，對遠端網站與 Firecrawl `:3002` 均無負載壓力。

---

## 4. 關鍵點 3：本地 LLM 單支耗時與總估時

- **實測基準（Phase 61 Pilot 10 支）**：`12:09:41`–`12:27:13`，共 1,052 秒 ÷ 10 支 = **平均 105 秒／支（約 1.75 分鐘／支）**，瓶頸在本地 `:8080` 35B LLM 生成 7 段 `EduContent` 與偶發重試。
- **總估時**：
  - 針對可接地的 **~175–200 支（扣 Pilot 10 支）**：`185 × 1.75 分鐘 ≈ 5.4 小時`（實務分 **5 批 × 40 支**，每批約 **70 分鐘**）。
  - 建議於**非尖峰時段**分批執行，並完全沿用 `llm_lock` 避免與日常門診／外展搶佔 `:8080`。

---

## 5. 關鍵點 4：分批、Checkpoint、續跑與失敗略過設計

- **Pilot 10 支處置**：直接沿用既有 `data/icd10/_nhi_edu_candidates/<topic_key>.json`，透過 `--resume` 自動跳過。
- **Checkpoint 檔**：於 `data/icd10/_nhi_edu_candidates/_checkpoint.json` 記錄每筆 `topic_key` 的狀態（`done` / `no_source` / `no_source_tcm` / `scrape_fail` / `safety_fail` / `llm_fail`）、錯誤碼與時間戳，每完成 1 筆即時 flush。
- **失敗隔離**：任何單筆失敗（超時、404、safety gate 未過）記錄於 checkpoint 後立即跳往下一筆，絕不中斷整批。

---

## 6. 可行性結論

**結論：可行（GO），但須先做兩項範圍收斂**：
1. 明確以 `visual_assets` 中 **314 支 `nhi-*`** 為母體（排除 `nhi200_v2` 內的 88 筆醫美／外科療程）。
2. 先產出完整對照表 `62-URL-MAP.json`（中醫 50 支與無對應來源者直接標 `null` / `no_source`，不硬抓），再對實際有穩定權威 URL 的 **~180–200 支** 分 5 批（每批 40 支、每批 ~70 分鐘）斷點續跑執行。
