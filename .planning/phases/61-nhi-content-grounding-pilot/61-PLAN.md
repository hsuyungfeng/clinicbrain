# 61-PLAN：nhi 動畫內容接地 Pilot（接 58-60，先 10 支）

> 作者：Claude（Planner）｜日期：2026-11-30｜狀態：草案，待 agy PLANCHECK/PRECHECK
> 專案：./clinicbrain｜工作目錄 cd /home/hsuyungfeng/DevSoft/clinicbrain

## 0. 背景與方向（使用者決策）
- 那 400 支 nhi 動畫（nhi400 200＋nhi200 200）**走內容接地**改善，**不碰藍圖**（Phase 11 證實：照醫師藍圖重算 17/21 變差）。
- 接地對象＝動畫的**旁白/衛教內容**（`clinic.db` `visual_assets.edu_json`），非藍圖、非 scene 動畫。
- 復用 58-60 管線：`src/visual/firecrawl_grounding.py`＋`data/icd10/source_url_map.json`＋本地 LLM＋provenance＋safety gate。
- **本 phase 只做 Pilot（10 支高頻 nhi）證明可行**，擴到 400 為後續 phase。

## 1. 現況（Claude 已查）
- nhi manifest 每筆有 `topic_key`(nhi-*)、`icd10`、`disease_name`（可對來源）。
- `visual_assets` 有 `ir_json`、`edu_json`、`edu_updated_at`（旁白/衛教在 edu_json）。
- 58-60 的 firecrawl_grounding 產出「接地候選」（provenance：source_url/sha/license；safety gate；cohort 無關）。

## 2. 任務（Pilot）
- T1 選 10 支高頻 nhi topic（用 src/soap/icd10_stats 或 manifest 前段；清單寫 61-PILOT-LIST.json），各對到 ICD→權威來源 URL（MedlinePlus/NHS/健康九九，沿用 source_allowlist 與 robots）。
- T2 對 10 支跑接地（復用 firecrawl_grounding 兩段式：scrape→本地 enrich_with_llm），產出**旁白接地候選**（繁中、禁劑量、附 provenance、過 safety gate），寫 data/icd10/_nhi_edu_candidates/<topic>.json（新目錄，不碰 edu_json 本體、不碰 clinic.db）。
- T3 品質報告：接地率/事實一致/安全，對照各 topic 現有 edu_json 標出「可改善點」（唯讀比對，不自動改）。
- T4 測試全 mock（來源對照、候選 provenance、safety gate、不動 clinic.db）。
- **不自動寫回 edu_json**；入庫＝人工醫師審核後，另 phase。

## 3. 紅線
- 正式 clinic.db/rag.db 唯讀；golden/blind/manifest 真值唯讀，hash 不變。
- 不改 edu_json 本體、不改藍圖/scene/動畫、不自動入庫、不重算影片、不排程。
- Brevo/外展無關；BREVO key 無關不碰。
- 不 push、不重啟；不碰無關檔。

## 4. 驗收
1. 61-PILOT-LIST.json 10 支＋來源 URL（缺標 null 說明）。
2. 至少 8/10 產出帶 provenance 的旁白接地候選、過 safety gate。
3. 品質報告列每支「現有 edu vs 接地候選」可改善點。
4. clinic.db/golden hash 不變；git diff 僅新增候選目錄/腳本/測試/pilot 清單。

## 5. §讨论项（agy PLANCHECK 回覆）
- D1：firecrawl_grounding 現有入口是否能直接吃「任意 nhi topic＋ICD＋來源 URL」產旁白候選，還是需薄包裝？
- D2：10 支高頻 nhi 怎麼選（icd10_stats 真實門診頻率 vs manifest 前段）？
- D3：健康九九/MedlinePlus 對這些 nhi ICD（多為一般內科/兒科/耳鼻喉）覆蓋度；查無對應文章的備援。
