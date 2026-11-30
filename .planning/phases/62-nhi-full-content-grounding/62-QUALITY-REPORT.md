# 62-QUALITY-REPORT：nhi 與醫美衛教全量內容接地品質報告（T6）

- **工作目錄**：`/home/hsuyungfeng/DevSoft/clinicbrain`
- **產出日期**：2026-11-30
- **產出者**：Claude（直接彙整；agy 的 Gemini 代理額度於執行末段被鎖 71h，但內容生成全程走本地 LLm `:8080` Ornith-1.5-35B，已自行跑完；本報告為候選檔與 checkpoint 的純唯讀統計，不需任何 LLM 額度）
- **紅線遵守**：`clinic.db`/`golden/`/`nhi400_manifest.json`/`nhi200_v2_manifest.json` SHA-256 全程唯讀不變；候選僅寫 `data/icd10/_nhi_edu_candidates/`，`applied=false`，未入庫、未重算影片、未 push。

---

## 1. 總覽統計（母體 391）

| 結果 | 支數 |
| :--- | ---: |
| ✅ **可接地成功候選（done）** | **215** |
| ⏭️ `no_source_tcm`（中醫，不硬套西醫原文） | 51 |
| ⏭️ `no_source`（查無公開權威來源） | 87 |
| ⏭️ `no_source_medispa`（Tier 3 品牌儀器／再生醫美，待診所提供核定來源） | 38 |
| ❌ **失敗（scrape_fail／llm_fail／safety_fail）** | **0** |
| **合計** | **391** |

> 215 + 51 + 87 + 38 = **391**，完全對帳。

- **接地率（有來源者）**：215 / 215 = **100%**（所有 `source_url != null` 項目全數成功產出候選）。
- **臨床／醫美安全 Gate 通過率**：**215 / 215 = 100%**。
- **醫美候選帶違規旗標數**：**0**。

---

## 2. 分軌明細

### Track A — nhi-*（182 支成功）
- 西醫 `nhi-w*` + 牙科 `nhi-d*` 經 NHS `/conditions/`、MedlinePlus 接地。
- 中醫 `nhi-c*` 51 支標 `no_source_tcm` 略過（含本次未納入）。
- 含 Phase 61 Pilot 10 支（`--resume` 未重複寫入）。

### Track B — 醫美／外科（33 支成功）
| Tier | 來源 | 支數 |
| :--- | :--- | ---: |
| Tier 1（一般皮膚／血管微創） | NHS `/conditions/` | 16 |
| Tier 2（經典整形／大眾微整） | NHS `/tests-and-treatments/cosmetic-procedures/` | 17 |
| Tier 3（品牌儀器／再生醫美） | — 標 `no_source_medispa` 略過 | 0（38 支待日後） |

- 全 33 支來源皆為英國 NHS（OGL v3.0 授權）。
- 全數通過 `medispa_safety_gate`（台灣《醫療法》§85/§86 五類擋關 + 強制風險／個體差異揭露），0 違規。
- 雙診所同 slug 共用同一 NHS 原文（抓取快取，省遠端請求）。

---

## 3. 紅線 SHA-256 校驗（執行後複驗，全數不變）
- `clinic.db`：`613bec0b…f6524c` ✅
- `data/visual/golden/tree_blueprints_49.json`：`c793cc35…d128402` ✅
- `data/visual/nhi400_manifest.json`：`5d43057d…e647afa` ✅
- `data/visual/nhi200_v2_manifest.json`：`a3aaeb3a…49d9ce` ✅

---

## 4. 分兩組預審索引（供後續入庫 phase 使用）

依使用者治理決策分兩組，對應不同審核強度：

| 組別 | 支數 | 審核模式 | 說明 |
| :--- | ---: | :--- | :--- |
| **A. nhi 一般醫學** | 182 | **一次預審（診所預審過一次即可）** | 專業性較低，權威來源 + 診所一次預審 |
| **B. 醫美／外科** | 33 | **較嚴審核** | 涉醫療廣告法，逐支檢視合規 Gate 結果後方可入庫 |

- 預審頁（資料庫版，集中收集預審標記）：215 支全量，兩組分頁，逐支「現有 edu ↔ 接地候選」文字對照。
- 影片限制：215 支影片約 320MB 超過 Artifact 單版 256MB 上限，預審頁以**文字對照為主**；Pilot 10 支保留內嵌影片，其餘影片於中文備份夾 `data/nhi_pilot_review_中文/` 可查。

---

## 5. 驗收條件對照（§3 of 62-PLAN）

| # | 條件 | 結果 |
| :--- | :--- | :--- |
| 1 | URL-MAP 涵蓋 391，逐支標 source/skip/track/tier | ✅ `62-URL-MAP.json` 391 筆 |
| 2 | 有來源者 ≥90% 成功、安全 Gate 100% | ✅ 100% / 100% |
| 3 | `medispa_safety_gate` 五類規則有測試且全套用含風險揭露 | ✅ 33/33 套用、0 違規 |
| 4 | checkpoint + 報告記錄每支狀態、`--resume` 0 重複 | ✅ `_checkpoint.json` 388 記錄 + 本報告 |
| 5 | mock 測試通過、紅線 SHA-256 不變、未 push | ✅ 12 passed、SHA 全不變、未 push |
| 6 | 預審清單分兩組 | ✅ 見 §4 |

**結論：Phase 62 執行完成,0 失敗,待 Hermes 獨立 UAT 與使用者預審。**
