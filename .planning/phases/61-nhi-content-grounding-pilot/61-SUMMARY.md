# Phase 61 執行摘要（nhi 動畫內容接地 Pilot — 10 支）

- **狀態**：已完成（`T1`–`T4` 全數通過，10/10 支成功產出旁白接地候選）
- **工作目錄**：`/home/hsuyungfeng/DevSoft/clinicbrain`
- **日期**：2026-11-30

---

## 1. 產出與變更清單

| 任務 | 檔案 | 說明 |
| :--- | :--- | :--- |
| T1 | `.planning/phases/61-nhi-content-grounding-pilot/61-PILOT-LIST.json` | 10 支門診常見一般內／兒／耳鼻喉 `nhi-*` 疾病與 NHS.uk 權威來源對照（註記 `soap_records=0` 故由 manifest 選題） |
| T2 | `scripts/ground_nhi_edu_pilot.py` | 薄包裝 `firecrawl_grounding.scrape_authoritative_markdown` → `edu_generator.generate_edu_content`，產出帶 provenance 與安全閘之 `EduContent` 候選 |
| T2 | `data/icd10/_nhi_edu_candidates/<topic_key>.json` | 10 份旁白接地候選（全數 `status="candidate"`、`applied=false`） |
| T3 | `.planning/phases/61-nhi-content-grounding-pilot/61-QUALITY-REPORT.md` | 唯讀品質與「現有 `edu_json` vs 接地候選」可改善點對照報告 |
| T4 | `tests/test_nhi_content_grounding_pilot.py` | 全 mock 單元測試（清單、provenance、安全 Gate 阻斷劑量、唯讀比對） |

---

## 2. Pilot 10 支實測與品質結果（`61-QUALITY-REPORT.md`）

- **接地率**：**10/10（100.0%）**（全數具備 `source_url`、`fetched_at_utc`、`markdown_sha256`、`license`）
- **臨床安全 Gate 通過率**：**10/10（100.0%）**（無劑量／療效保證字樣，均含就醫警訊提醒）
- **改善重點摘要**：
  - 10 支皆補齊權威醫學原文 provenance（NHS OGL + SHA-256）。
  - 其中 5 支（`nhi-w003-j0390`、`nhi-w005-j11-1`、`nhi-w008-j20-9`、`nhi-w010-j18-9`、`nhi-w210-k21-9`）擴充了急診紅旗警訊項目數，且 9 支三幕旁白總字數較舊版更充實（141–173 字提升至 153–236 字）。

---

## 3. 驗證與紅線檢查

- **單元測試（T4）**：`.venv/bin/pytest tests/test_nhi_content_grounding_pilot.py -q` → **`4 passed in 1.58s`**。
- **唯讀檔案 SHA-256 校驗（與 baseline 完全一致）**：
  - `clinic.db`: `613bec0bce920901022d52c9dc9fc208bf4de507c3386805f72e861363f6524c`
  - `data/visual/golden/tree_blueprints_49.json`: `c793cc354fcb9ed6e8e94914fbfcfe6b553928c37b6a2706c6ac83df4d128402`
  - `data/visual/nhi400_manifest.json`: `5d43057d654c67bd7e9fd890214a17a712b6e707db4be04cbdd7e8705e647afa`
  - `data/visual/nhi200_v2_manifest.json`: `a3aaeb3a6a1e1061de7440c2a2e5bef25d607eef4203a8a16b950e5ec249d9ce`
- **未執行動作確認**：未修改 `clinic.db`、`edu_json` 本體、`rag.db`、藍圖／影片，未自動入庫、未 push、未重啟服務。
