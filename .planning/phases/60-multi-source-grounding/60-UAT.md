# Phase 60 UAT — 多來源權威接地（MedlinePlus＋健康九九）

- **專案**：clinicbrain（`/home/hsuyungfeng/DevSoft/clinicbrain`）
- **驗收類型**：獨立驗收（只讀驗證，不改程式、不 push、不重啟、不碰 `golden/`／`blind/`）
- **輸入**：`.planning/phases/60-multi-source-grounding/60-PLAN.md`、`60-SUMMARY.md`
- **日期**：2026-11-29 CST
- **結論**：**7 / 7 全 PASS** ✅

---

## 驗收結果總表

| # | 驗收項 | 結果 | 證據 |
| :--- | :--- | :--- | :--- |
| 1 | pytest 兩檔須 40 passed | **PASS** | `.venv/bin/pytest tests/test_icd10_primary_care.py tests/test_firecrawl_grounding.py -q` → **40 passed in 12.91s**（0 failed，0 skipped） |
| 2 | 7 檔：nhs×3／medlineplus×3／health99×1；皆 `status:candidate/applied:false/extraction_source=llm/fallback_reason=None`；medlineplus／health99 的 `provenance.source_name` 與 `source_url` 正確 | **PASS** | 見下「候選檔逐檔核對」 |
| 3 | `source_url_map.json` 覆蓋 3 ICD×3 來源，感冒／中耳炎 health99 標 `null` 且 SUMMARY 有說明 | **PASS** | `data/icd10/source_url_map.json`：`J06.9.health99=null`、`H66.90.health99=null`、`J45.909.health99=https://health99.hpa.gov.tw/health99/Contents?nodeId=97`；SUMMARY §2 明述 302 迴圈未查得 |
| 4 | 讀碼：`extract_and_validate_candidate` 新增 `source_name/native_zh` 可選、不傳維持原檔名（向後相容）、health99(zh-TW) 走免翻譯 prompt | **PASS** | 簽章 `firecrawl_grounding.py:214-215`；`native_zh` 由 `language==zh-TW` 自動推（L232）；`_build_grounded_prompt` 繁中分支 L178-182 免翻譯 |
| 5 | 独立 sha256sum catalog／golden 與 SUMMARY 一致（真值未變） | **PASS** | `2c0c5d8f525fb1da344c5e348e028b20ae501752afea78e3b5d226beed5eb726`（catalog）／`c793cc354fcb9ed6e8e94914fbfcfe6b553928c37b6a2706c6ac83df4d128402`（golden），與 SUMMARY §4 全同 |
| 6 | 報告 `reports/grounding/20261129.md` 有分來源 `llm_grounding_rate`、跨來源矛盾檢查、建議主來源僅供參考不自動合併 | **PASS** | 報告 §2.1 各來源真·接地率表（health99 1/1、medlineplus 3/3、nhs 3/3，皆 100%）；§2.2 跨來源對照＋規則式矛盾檢查（全「無」）＋建議主來源（人工審核用） |
| 7 | （紅線）未自動入庫／未改 catalog／未碰 golden／clinic.db 未改 | **PASS** | 全部 7 檔 `applied:false`；`git diff --stat` 無 catalog／golden 改動；`clinic.db` mtime 仍 `2026-11-29 11:07:27`（本 session 前） |

---

## 候選檔逐檔核對（項目 2 證據）

```
icd-h6690-otitis-media__medlineplus.json  status=candidate applied=False source=llm  fallback=None  source_name=medlineplus   url=.../earinfections.html ✅
icd-h6690-otitis-media__nhs.json          status=candidate applied=False source=llm  fallback=None  source_name=None            url=.../nhs.uk/.../ear-infections/ ✅
icd-j069-uri__medlineplus.json            status=candidate applied=False source=llm  fallback=None  source_name=medlineplus   url=.../commoncold.html ✅
icd-j069-uri__nhs.json                    status=candidate applied=False source=llm  fallback=None  source_name=None            url=.../nhs.uk/.../common-cold/ ✅
icd-j45909-asthma__health99.json          status=candidate applied=False source=llm  fallback=None  source_name=health99      url=.../health99/Contents?nodeId=97 ✅
icd-j45909-asthma__medlineplus.json       status=candidate applied=False source=llm  fallback=None  source_name=medlineplus   url=.../asthma.html ✅
icd-j45909-asthma__nhs.json               status=candidate applied=False source=llm  fallback=None  source_name=None            url=.../nhs.uk/.../asthma/ ✅
```

- 計數：`nhs`×3、`medlineplus`×3、`health99`×1，共 **7 檔** ✅
- 全部 `extraction_source=llm`、`fallback_reason=null`（真·原文接地 7/7，無 `offline_fallback`）✅
- `medlineplus`／`health99` 的 `provenance.source_name` 正確對應來源；三檔 `source_url` 與 `source_url_map.json` 一致 ✅

## 向後相容核對（項目 4 證據）

- `nhs` 三檔為 Phase 58 原檔**僅改名**：`diff -q <(git show HEAD:.../<topic>.json) .../__nhs.json` 三者皆 **IDENTICAL**，內容零改動 ✅（符合 PLAN §3 紅線）
- `git status --short`：原 `<topic>.json` 為 `D`、`<topic>__nhs.json` 為 untracked，未改任何既有檔案內容。

---

## 程式碼證據（項目 4）

- 簽章（L202-216）：`extract_and_validate_candidate(entry, source_url, *, ..., max_attempts=3, source_name: Optional[str] = None, native_zh: Optional[bool] = None) -> Dict[str, Any]`
- `source_name` 後相容（L228-230、L277）：`clean_source = source_name.strip() if ... else None`；`provenance["source_name"]` 僅在 `clean_source` truthy 時寫入；輸出檔名 `stem = f"{topic_key}__{clean_source}" if clean_source else topic_key` → **未傳 `source_name` 維持原檔名**。
- `native_zh` 自動推（L232）：`is_native_zh = (provenance.get("language") == "zh-TW") if native_zh is None else bool(native_zh)` → health99（zh-TW）`is_native_zh=True`。
- 免翻譯 prompt（L178-182）：`native_zh=True` 用「请直接依据下方繁體中文權威原文精煉為衛教摘要，勿改寫臨床事實」；else（L183-185）用「翻譯並彙整為繁體中文」。health99 確實走免翻譯分支 ✅。
- 不入庫（L256-279）：只寫入 `_candidates/<stem>.json`，`applied: False`，不改 catalog。

## 報告證據（項目 6）

- `eval_grounding_quality.py` 新增 `summarize_cross_source()`（L203，規則式跨來源矛盾檢查＋建議主來源，標註「不自動合併」）、`_infer_source_name()`。
- 報告 §2.1 各來源真·原文接地率表；§2.2 「主題跨來源對照與矛盾檢查」全列「無」；「建議主來源（人工審核用）」明確註明人工用途。
- SUMMARY §3 同述：分來源 rate（health99 1/1、medlineplus 3/3、nhs 3/3，皆 100%）；跨來源矛盾全無；建議主來源「僅供人工審核參考，無自動合併」。

---

## 獨立評語

1. **多來源並列是否確實未自動合併入庫——是，確未自動入庫。** 全部 7 檔 `status:"candidate"`／`applied:false`，僅落 `_candidates/` 子目錄；`extract_and_validate_candidate` 只寫檔不碰 catalog，`eval_grounding_quality.py` 報告明確標示「不自動合併入庫」，`summarize_cross_source()` 只做規則式（非 LLM）矛盾檢查與建議主來源提示。醫師審核前不會有任何一筆進入 `clinic.db`／動畫管線，符合 PLAN §3 紅線。

2. **NHS 檔改名後 `provenance.source_name=None` 是否需修正——不需要，這是刻意向後相容。** `extract_and_validate_candidate` 設計為「未傳 `source_name` 即維持原檔名、不寫 `source_name`」，Phase 58 原始 NHS 檔的 `provenance.source_name` 本就是 `None`（`diff` 證實 `__nhs.json` 與 HEAD 完全相同）。此為 58/59 既有行為的延續，非遺漏。唯一實際影響是報告授權列由 `_infer_source_name()`／報告固定串推出（NHS=OGL v3.0）——權威來源標記仍完整，`source_name=None` 不損可追溯性；若要補齊可選參數傳入 `"nhs"`，屬可選強化，非 defect。

3. **健康九九繁中內容品質——單筆成功、可信度高、但覆蓋有限。** 氣喘（`nodeId=97`）以繁中免翻譯 prompt 成功萃取，`extraction_source=llm`、真·接地率 100%、安全 Gate PASS，且直接以 HPA 繁中原文精煉，理論上最貼近台灣病患語境，醫師將之設為 J45.909 建議主來源合理。但健康九九僅 1/3 ICD 成功（J06.9 與 H66.90 站內搜尋頁 302 迴圈未查得獨立衛教頁，已標 `null` 並說明），故 J06.9 與 H66.90 仍只有 nhs＋medlineplus 兩個英文來源並列、無繁原生來源交叉驗證。健康九九內容來自政府 HPA 衛教館，來源可信度高，但單筆無多來源比對，醫師審核時宜以英文來源互補其細節完整性。

---

## 安全核記

- **真值未變**：catalog SHA-256、golden SHA-256 均與 SUMMARY 一致；`git diff --stat` 不涉及 `golden/`、`primary_care_36_catalog.json`、manifest。
- **clinic.db 未動**：`clinic.db` mtime 仍為 `2026-11-29 11:07:27`（本 session 之前，與 Phase 58/59 相同），本回合零寫入 → 判定為既有 live 服務改動，非本輪。
- **未執行動作**：未入庫、未合併、未 commit、未 push、未重啟服務。
- 本次改動全部為 untracked／plan-allowed（`firecrawl_grounding.py`、`eval_grounding_quality.py`、`source_url_map.json`、`source_allowlist.json`、7 檔候選、報告、`test_firecrawl_grounding.py`），符合 PLAN §4 驗收條件 4。
