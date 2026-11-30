# 62-CONTEXT：nhi 全量內容接地（400 支）— 規劃用結論交接（Claude → agy）

> 來源：承 Phase 58–61。本檔是 Claude 與使用者討論後的結論，交 agy 先做可行性 PRECHECK 與 PLAN 草案。
> 專案：./clinicbrain｜工作目錄 `cd /home/hsuyungfeng/DevSoft/clinicbrain`

## 1. 目標
把全量 nhi 動畫（3 幕向量解說卡）的**旁白/衛教內容（`edu_json`）走「內容接地」**改善，**不碰藍圖/scene、不重算影片**（Phase 11 已證實照藍圖重算會變差）。接 58–61 管線，Pilot 10 支已三方驗收通過（10/10 接地、safety 全過、真值 hash 不變）。

## 2. 範圍（Claude 已清點）
- manifest 共 **400 主題**：`nhi400_manifest.json` 200 ＋ `nhi200_v2_manifest.json` 200。
- 已算繪 **399 支 `*_landscape.mp4`**（`data/videos/`，已 gitignore）。
- Pilot 已完成的 10 支在 `data/icd10/_nhi_edu_candidates/`，本 phase 處理**其餘約 390 支**（Pilot 10 支可沿用或重算，agy 評估）。

## 3. 方法（沿用 61 Pilot，已驗證可行）
- 薄包裝 `src/visual/firecrawl_grounding.scrape_authoritative_markdown(url)` → `src/visual/edu_generator`（build_edu_prompt + _default_edu_llm + _check_edu_compliance）→ 產 `EduContent` 候選。
- 候選寫 `data/icd10/_nhi_edu_candidates/<topic_key>.json`，`status=candidate`、`applied=false`，附 provenance（source_url/fetched_at_utc/markdown_sha256/license）＋過 safety gate（禁劑量/療效保證、含就醫警訊）。

## 4. 治理（使用者新定，重要）
一般醫學衛教，**專業門檻不高**：**「抓權威來源 → 使用者一次預審 → 入庫」**即可，**不需每位醫師逐一審核**。
- 來源白名單：NHS `/conditions/`、MedlinePlus、健康九九等（沿用 `source_allowlist.json` 與 robots）。
- 預審工具：已有審核頁（Artifact，可擴到 400 支分組/分頁）。
- 入庫（寫回 `edu_json`）為**預審後的另一步**，本 phase **不自動入庫**。

## 5. agy 要在 PRECHECK 實測釐清的關鍵點
1. **來源覆蓋率**：對 400 支 topic 的 ICD/疾病，權威站實際能對到乾淨文章的比例；查無來源的備援或「標記略過」規則（**抽測即可，勿大量爬網**）。
2. **Firecrawl 負載/robots/Crawl-delay**：400 次抓取的分批、限速、可續跑設計；:3002 現況。
3. **本地 LLM 時間/續跑**：單支 enrich 耗時 × 390，總估時；中斷後可續跑（已完成者跳過）。
4. **分批與失敗處理**：批次大小、checkpoint、no-source/safety-fail 的記錄與略過，不中斷整批。

## 6. 紅線（不可違反）
- 正式 `clinic.db`/`rag.db` 唯讀；`golden/`、`blind/`、manifest 真值唯讀，SHA-256 不變。
- 不改 `edu_json` 本體、不改藍圖/scene/動畫、**不重算影片**、不自動入庫、不排程、不 push。
- 候選一律進 `data/icd10/_nhi_edu_candidates/`（與 58–61 隔離，不覆蓋）。
- 遇計畫外變更或阻斷先回報 Claude，不得自行擴大範圍。

## 7. 交付（agy 本次產出）
- `62-PRECHECK.md`：§5 四點的實測結果＋估時＋可行性結論（含「400 支中可接地 vs 需備援/略過」的估計）。
- `62-PLAN-draft.md`：分批/續跑/驗收條件的 PLAN 草案（供 Claude 定稿）。
- 回報 pane `wB:p1`（寫完產出檔為準，AGENTS.md §4.4）。

> 下一步：agy 交 PRECHECK＋PLAN 草案 → Claude 定稿正式 `62-PLAN` → agy `62-PLANCHECK` PASS → 使用者授權後分批執行。
