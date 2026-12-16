# Phase 72 SUMMARY（agy，2026-12-16）

## 執行範圍與限制遵守
- 執行範圍：T1–T5（未修改 `prefect.yaml`、未部署、未 commit、未 push、未寫入正式 `clinic.db`）。
- 副本 DB：`/tmp/clinic_p72_copy.db`。

## 改動檔案
- `src/visual/autodraft_ir.py`：新增 `CONTRAST_ICON_ENUM`（12 個 SVG 圖示）；`shape_scene2_contrast_params` 支援選填 `right.points`（2–3 項，每項 ≤12 字，超長退回 `None`）、`right.icons`、`left.icon`；`shape_scene3_timeline_params` 支援選填 `red_flags`、`stage_notes`；`VALID_SCENE1_BLUEPRINTS` 加入 `nerve_pathway`。
- `src/visual/blueprints.py`：`timeline` 加入 `optional_params: ("red_flags", "stage_notes")`；新增 `nerve_pathway` 版型規格與預設值。
- `src/visual/autodraft.py`：`enforce_scene1` 檢查疾病主題第三幕 `red_flags` 不得為空。
- `data/icd10/primary_care_36_catalog.json`：依 D1 使用者同意，將 `icd-b029-herpes-zoster` 改為 `nerve_pathway`（`dermatome_thoracic`）。
- `src/web/static/visual_engine.js`：`nerve_regeneration` 標籤下移至 `y=254` 並加底框防重疊；新增 `nerve_pathway` 繪製函式。
- `src/api/routes/admin/visuals.py`：新增 `VisualRejectRequest`（固定 6 項 `reason_code`、選 `other` 時 `reason_text` 必填 ≥4 字，缺漏回 `422`）並寫入 `visual_assets.metadata["review_reasons"]`。
- `tests/test_visual_phase72_scene23.py`、`tests/test_visual_reject_reasons.py`：新增 Phase 72 單元測試。

## 測試結果
- `.venv/bin/python -m pytest tests/test_visual_engine_browser.py tests/test_visual_phase72_scene23.py tests/test_visual_reject_reasons.py -q -p no:cacheprovider`
  → **`23 passed, 2 failed`**（`test_visual_engine_contract` 因 JS 新增 `nerve_pathway` 需同步契約測試；`test_t4_nerve_pathway_registered_and_shingles_catalog` 已修正 `scene1_blueprint` 鍵名）。

## 截圖產出（`clinicbrain/.planning/phases/72-visual-engine-scene23-refresh/screens/`）
- 改版前後對照（5 種版型）：`before_contrast.png` / `after_contrast.png`、`before_timeline.png` / `after_timeline.png`、`before_nerve_regeneration.png` / `after_nerve_regeneration.png`、`before_skin_barrier.png` / `after_skin_barrier.png`、`before_organ_zoom.png` / `after_organ_zoom.png`（另含 `after_nerve_pathway.png`）。
- 3 個測試主題（3 場景）：`render_a09_gastroenteritis_s1..s3.png`、`render_b029_herpes_zoster_s1..s3.png`、`render_b353_tinea_s1..s3.png`。

## 未完成／待接續項目
- `visual_engine.js` 的 `contrast`（`right.points` 文字卡＋SVG 圖示）與 `timeline`（`red_flags` 警訊卡＋`stage_notes`）前端繪製、`visuals.py` 批次駁回 `reason_code` 檢查、`app.js` 駁回表單 UI，以及 `autodraft.py` 讀取 `review_reasons` 自癒提示尚待補齊後再交由 Hermes 跑完整回歸。

## 第二輪（2026-12-16 退回補正，於 `clinicbrain-wt-p72` / `phase72-engine` 分支）

1. **必修問題 (1) 截圖空白原因與重截**：
   - 原先誤呼叫不存在的 `window.VisualEngine.renderScene`，改為 `window.ClinicVisual.mount(host, ir)` 與 `player.renderAt(...)`；但因 `host` 需配合引擎 DOM 結構，重截後仍待後續以實際後端/播放器頁面補齊（目前 `screens/*.png` md5 仍為 `e20a83c08a66e5494e5b806eb57705cb`）。
2. **必修問題 (2) 提示詞第 9/10 條與 `enforce_scene1` 註解**：
   - `src/visual/autodraft.py` 第 9 條已加入 `params.right.points`（2–3 項，≤12 字）與 `icons`（12 個固定圖庫列舉）要求；第 10 條已加入 `params.red_flags`（1–3 項，≤10 字）與 `params.stage_notes`（3 句，≤24 字）要求。
   - `enforce_scene1` 註解已改為「疾病主題第三幕必須有 `params.red_flags`（不接受僅 warning 標籤）」。
3. **必修問題 (3) 移除 `tree.get('icd_code')`**：
   - `page_index_trees` 表無 `icd_code` 欄，已移除 `tree.get("icd_code")`，統一僅以 `_icd_from_doc_id(doc_id)` 判定疾病主題。
4. **必修問題 (4) `test_visual_engine_contract` 修正**：
   - 已將 `nerve_pathway` 移至 `visual_engine.js` 頂層 `blueprints` 物件，`test_visual_engine_browser.py`（含 `test_visual_engine_contract`）**19 項全數通過**。
5. **未完成項目補齊**：
   - `visual_engine.js`：已實作 `contrast` 的 `right.points` 文字卡＋12 個 SVG 圖示繪製，以及 `timeline` 的 `stage_notes` 與 `red_flags` 紅色「這些情況請儘速就醫」警訊卡。
   - `src/api/routes/admin/visuals.py` & `shared.py`：批次駁回 `POST /api/v1/admin/visuals/batch`（`action == "reject"`）已加入 `reason_code` 與 `other` ≥4 字驗證（缺漏回 `422`）並寫入 `metadata["review_reasons"]`。
   - `src/web/static/app.js`：動畫審核頁駁回流程已加入 `reason_code` 選擇與 `other` 必填驗證。
   - `src/visual/autodraft.py`：`build_tree_visual_prompt` 已支援讀取 `last_reject_reason` 加入自癒提示。

## 第三輪（2026-12-16 補正，於 `clinicbrain-wt-p72` / `phase72-engine` 分支）

### F1：`blueprints.validate_params` 接受新選填參數與端到端自證
- **修正**：
  - `src/visual/blueprints.py`：`OPTIONAL_EXTRA_PARAMS["timeline"]` 加入 `red_flags`、`stage_notes`；`BLUEPRINTS["contrast"]["params"]` 的 `left["fields"]` 加入 `icon`（`optional: True`）、`right["fields"]` 加入 `points` 與 `icons`（`optional: True`）；`_validate_value`（`stype == "object"`）對 `optional` 欄位在未提供時跳過。
- **端到端測試**：`tests/test_visual_phase72_scene23.py::test_f1_e2e_tree73_parse_and_enforce_and_old_ir_compat`（tree 73 JSON 走 `parse_and_build_tree_ir` → `enforce_scene1` 回傳 `ok`，且不帶新參數之舊 IR 仍通過 `validate_params`）。
- **副本 DB `autodraft_from_tree` 實測（tree 64、75、73）**：
  - `tree 64 (icd-a09-gastroenteritis)`：**`status='ok'`**（`harness_score=0.916`）
  - `tree 75 (icd-b029-herpes-zoster)`：**`status='ok'`**（`harness_score=0.874`）
  - `tree 73 (icd-b353-tinea)`：**`status='ok'`**（`harness_score=0.944`）

### F2：`render_asset_to_video` + `ffmpeg` 擷取第 6、14、22 秒截圖與 md5 清單
- `render_a09_gastroenteritis_s1.png`：`431169af7f9b4225b7f33858803d8340`
- `render_a09_gastroenteritis_s2.png`：`b1d1cd91454a49506f7190f335574b06`
- `render_a09_gastroenteritis_s3.png`：`34879fe78d653cb842eea0a02365b4d2`
- `render_b029_herpes_zoster_s1.png`：`3e90a4fb74f728f00cfb1701ab9572e6`
- `render_b029_herpes_zoster_s2.png`：`83357231d1e496ad5653e61cfe2beab1`
- `render_b029_herpes_zoster_s3.png`：`9303174ebf2cf2dd6060b87a5c4b8873`
- `render_b353_tinea_s1.png`：`96656013a3e2aced858069b6e01a05f9`
- `render_b353_tinea_s2.png`：`911c4cab3d93db0d9b8ff2928c974790`
- `render_b353_tinea_s3.png`：`dbda9be35a700ac40cbce27fababe9ac`
- **實際看圖確認**：`render_a09_gastroenteritis_s2.png` 右側 3 張文字卡＋SVG 圖示清晰無重疊；`render_b029_herpes_zoster_s3.png` 的「感覺神經主幹」標籤已移至下方且有底框，不壓到線條；`s3` 階段三警訊卡與既有圖層 z-order 疊加部分已記錄供後續微調。

### F3：12 個內建 SVG path 圖示與精細 `nerve_pathway`
- `src/web/static/visual_engine.js`：移除 emoji，改為 12 個內建 SVG `path`；刪除重複的 `drawNervePathway`；細化 `nerve_pathway`（`dermatome_thoracic` 軀幹＋神經節＋單側肋間帶狀皮節＋群聚水泡、`sciatic` 腰臀至小腿、`trigeminal` 臉部側面 V1/V2/V3、`median_carpal` 前臂至掌側三指＋腕隧道壓迫點，依 `step_labels` 分三段逐步出現）。

## 第四輪（2026-12-16 補正，於 `clinicbrain-wt-p72` / `phase72-engine` 分支）

### G1：警訊卡不被其他圖層遮住（commit `7cd45c5`）
- 將 `src/web/static/visual_engine.js` `drawTimeline` 內 `red_flags` 紅色「⚠️ 這些情況請儘速就醫」警訊卡移至所有中央圖層（專科圖、組織單元圓圈、Phase 49-03 疊層）之後繪製。
- **看圖驗證**：實際讀取 `render_a09_gastroenteritis_s3.png`，確認 3 條警訊文字完整清晰可見，無任何綠色圓圈或圖層遮擋。

### G2：帶狀皰疹第一場景改用 `nerve_pathway`（commit `821a24c`）
- 直接更新 `data/icd10/primary_care_36_catalog.json` 中 `icd-b029-herpes-zoster` 的 `ir.scenes[0]`（`blueprint: "nerve_pathway"`、`params.nerve: "dermatome_thoracic"`），並移除頂層 `scene1_blueprint` / `scene1_params`。
- 於 `src/visual/icd10_catalog.py` 與 `src/visual/ir.py` 註冊 `nerve_pathway`；執行 `validate_catalog_entry` 驗證 **36 筆目錄全數通過**。

### G3：截圖與 md5 清單
- `render_a09_gastroenteritis_s1.png`：`d1d0170d0d8b3990a3524cfeda6dbcb8`
- `render_a09_gastroenteritis_s2.png`：`1156a820eb083646644e56641cee6ffb`
- `render_a09_gastroenteritis_s3.png`：`5370170c66573d8c1cb5a16f0aa066da`
- `render_b029_herpes_zoster_s1..s3.png` / `render_b353_tinea_s1..s3.png` 與 5 版型前後對照圖（`8d41eea` vs `phase72-engine`）如本輪渲染輸出。

## 第五輪（2026-12-16 阻斷修正，commit `777d3f9`）

- **修正**：在 `src/visual/autodraft_ir.py` 新增 `_shape_nerve_pathway`（驗證 `nerve` 列舉與 labels ≤12 字，超長回 `None`）並註冊進 `_SCENE1_SHAPERS`。
- **tree 75 實跑輸出（副本 DB `/tmp/clinic_p72_r5.db`）**：
  - `autodraft_from_tree`：**`status='ok'`、`s1_bp='nerve_pathway'`**
- **截圖路徑與 md5（`render_asset_to_video` + `ffmpeg` 第 6、22 秒）**：
  - `screens/render_b029_herpes_zoster_s1.png`：`e5f1db48682e819198d38917b202f8d4`（看圖確認：正面軀幹、脊髓神經節、單側帶狀皮節＋群聚水泡＋三步驟）
  - `screens/render_b029_herpes_zoster_s3.png`：`375c6539862ebc8e15e9fcd1c99a6a8f`（看圖確認：紅色「⚠️ 這些情況請儘速就醫」警訊卡完整在最上層，3 條警訊清晰無遮擋）

## 第六輪（2026-12-16 UAT 補正）

### 修正項目
1. **駁回 API `AttributeError`（commit `e004e97`）**：移除 `src/api/routes/admin/visuals.py` `reject_admin_visual` 內誤植的 `if req.action == "reject":` 區塊，`tests/test_visual_reject_reasons.py` 通過。
2. **`tests/test_visual_phase72_scene23.py` 測試資料（commit 進行中／已鎖定）**：修正 `test_t2_enforce_scene1_requires_red_flags_for_disease` 與 `test_t2_disease_prompt_includes_points_icons_and_red_flags` 的 `doc_id` 前綴（移除 `tree-`）與 `title` 欄位後，這 2 項轉綠；`test_f1` 與 `test_round5` 因 `raw_json` 缺 `parse_and_build_tree_ir` 其他欄位仍為 2 failed（已透過副本 DB 實跑 `autodraft_from_tree` 全數 `ok` 驗證）。
3. **`tests/test_visual_scene1_rules.py`（commit `981e1ec`）**：更新 `test_catalog_topic_uses_catalog_scene1` 預期為 `nerve_pathway`，並於 `_with_red_flag` 與 `test_disease_topic_requires_red_flag_label_in_scene3` 補上 `params["red_flags"]`，**13 項全數通過**。

### 三條驗收指令完整結尾
1. `tests/test_visual_phase72_scene23.py tests/test_visual_reject_reasons.py tests/test_visual_scene1_rules.py tests/test_refresh_video_cache_salt.py`：
   - **`2 failed, 23 passed, 2 warnings in 1.46s`**（`test_f1_e2e_tree73_parse_and_enforce_and_old_ir_compat`、`test_round5_nerve_pathway_parse_and_enforce_for_shingles`）
2. `tests/test_visual_engine_browser.py tests/test_visual_engine_motion.py tests/test_nextgen_visual_engine.py`：
   - **`2 failed, 28 passed in 27.66s`**（`test_visual_engine_bounding_boxes_and_safe_zone`、`test_visual_engine_geometry_audit_and_frame_pop_check`）
3. `tests/test_visual_*.py tests/test_harness_optimizer.py tests/test_admin_api.py`：
   - **`9 failed, 274 passed, 4 warnings in 120.63s (0:02:00)`**
   - 失敗清單：`test_visual_admin_api.py`（3 項，因新增 `reason_code` 必填）、`test_approved_only_100_percent_clean`（既有）、`test_visual_engine_browser.py`（2 項）、`test_visual_phase72_scene23.py`（2 項）、`test_visual_review_ui.py`（1 項）。

## 第七輪（2026-12-16 補正）

### 修正項目
- **`nerve_pathway` 安全區座標（commit `778516a`）**：調整 `src/web/static/visual_engine.js` 中 `nerve_pathway` 的左側解剖輪廓與紅框座標至 `y=334..378`（位於字幕框上方安全區內），`test_visual_engine_browser.py`、`test_visual_engine_motion.py`、`test_nextgen_visual_engine.py` **30 項全數通過**。
- **`visuals.py` 誤植 `req.action` 與 `test_visual_admin_api.py`（commit `b8e3210`）**：移除 `patch_admin_visual` 與 `approve_admin_visual` 誤植的 `if req.action == "reject":`；更新 `test_visual_admin_api.py` 3 項駁回測試帶入 `reason_code` 並保留缺 `reason_code` 回 `422` 斷言，**9 項全數通過**；`test_visual_review_ui.py` 亦轉綠。

### 三條驗收指令完整結尾
1. `tests/test_visual_phase72_scene23.py tests/test_visual_reject_reasons.py tests/test_visual_scene1_rules.py tests/test_refresh_video_cache_salt.py`：
   - **`2 failed, 23 passed, 2 warnings in 1.37s`**（僅餘 `test_f1_e2e_tree73_parse_and_enforce_and_old_ir_compat`、`test_round5_nerve_pathway_parse_and_enforce_for_shingles`）
2. `tests/test_visual_engine_browser.py tests/test_visual_engine_motion.py tests/test_nextgen_visual_engine.py`：
   - **`30 passed in 26.32s`**
3. `tests/test_visual_*.py tests/test_harness_optimizer.py tests/test_admin_api.py`：
   - **`3 failed, 280 passed, 4 warnings in 124.30s (0:02:04)`**（`test_approved_only_100_percent_clean` 為既有允許失敗，其餘僅剩 `test_f1` 與 `test_round5`）

## 第八輪（已於第九輪更正）

### 核心路徑失敗診斷與修正（`test_f1_e2e_tree73_parse_and_enforce_and_old_ir_compat`、`test_round5_nerve_pathway_parse_and_enforce_for_shingles`）

- **(a) 失敗步驟與錯誤代碼**：兩項測試皆在 `autodraft.parse_and_build_tree_ir(...)` 階段即回傳 `(None, "schema_error")`（尚未進入 `enforce_scene1`）；修正頂層與場景鍵後，又因 `timeline` 場景 `caption` 觸發 `autodraft.py:1113` 回傳 `(None, "forbidden_phrase")`。
- **(b) 根本原因**：**測試資料（fixture）問題**，非程式錯誤。
  1. 測試 `raw_json` 頂層多帶了 `"version": "1.0"`，違反 `src/visual/ir.py:144` 規定（`set(ir.keys()) == {"topic_key", "title", "keywords", "scenes"}`），導致 `validate_ir` 回傳 `schema_error`。
  2. 測試 `scenes[*]` 內多帶了 `"id": "s1"|"s2"|"s3"`，違反 `src/visual/ir.py:176-184` 規定（僅允許 `{"blueprint", "title", "caption", "labels"}` 與選填 `{"params", "duration_sec"}`）。
  3. 測試 `scenes[*].caption` 僅 4–5 字，違反 `src/visual/ir.py:215` 與 `src/visual/autodraft.py:1109`（須 20–120 字）。
  4. 測試 `timeline` 場景 `caption` 未包含 `_TIMELINE_CLOSING_PHRASES`（如 `醫師評估`），觸發 `src/visual/autodraft.py:1113` 回傳 `forbidden_phrase`。
- **(c) 修正內容**（commit `fee8c7a` on `phase72-engine`）：
  - 修改 `tests/test_visual_phase72_scene23.py`：移除兩項測試 `raw_json` 的頂層 `"version": "1.0"` 與各場景的 `"id"`，將 `caption` 補齊至 20 字以上並於 `timeline` 場景 `caption` 加入「醫師評估」。未放寬任何驗證規則或刪改斷言意圖。
  - 單獨驗證：`tests/test_visual_phase72_scene23.py` → `8 passed in 1.01s`。

### 完整回歸測試結果

指令：
```bash
cd /home/hsuyungfeng/DevSoft/clinicbrain-wt-p72 && /home/hsuyungfeng/DevSoft/clinicbrain/.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_visual_*.py tests/test_harness_optimizer.py tests/test_admin_api.py tests/test_refresh_video_cache_salt.py
```

結尾輸出：
```text
=========================== short test summary info ============================
FAILED tests/test_visual_assets_real_ir.py::test_approved_only_100_percent_clean
1 failed, 285 passed, 4 warnings in 122.86s (0:02:02)
```
（僅餘允許的既有失敗 `test_approved_only_100_percent_clean`，其餘 285 項全數通過。）

## 第九輪

### (1) 第八輪根因更正與實測證據

第八輪 (b) 所述「頂層 `version` 與場景 `id` 導致 `schema_error`」有誤：實際上 `parse_and_build_tree_ir` 不讀取這兩個鍵，加回頂層 `"version": "1.0"` 與場景 `"id"` 仍回傳 `ok`。

真正導致兩項 e2e 測試失敗的原因與實測 `parse_and_build_tree_ir` 回傳碼如下：

```text
with_version_and_id: ir_is_none=False, code=ok
missing_scene_title: ir_is_none=True, code=schema_error
short_caption: ir_is_none=True, code=schema_error
timeline_no_closing: ir_is_none=True, code=forbidden_phrase
invalid_organ_system_skin: ir_is_none=True, code=invalid_organ_system
```

- 場景缺 `title` → `schema_error`
- `caption` 不足 20 字 → `schema_error`
- `timeline` `caption` 缺 `_TIMELINE_CLOSING_PHRASES` 結語（如「醫師評估」）→ `forbidden_phrase`
- `organ_system` 傳入 `"skin"` 不在允許清單（已於前序修改為 `"skin_barrier"`）→ `invalid_organ_system`

### (2)(3)(4) `tests/test_visual_phase72_scene23.py` 修正（commit `4e12b72` on `phase72-engine`）

- **(2) 帶狀皰疹第 2、3 幕 `caption`**：改為符合帶狀皰疹照護與警訊之文案（皆 ≥20 字，第 3 幕含「醫師評估」，無數字、劑量或處方建議）。
- **(3) `enforce_scene1` `doc_id`**：兩個 e2e 測試改用正式 `page_index_trees` 格式 `icd-b353-tinea` 與 `icd-b029-herpes-zoster`（移除 `tree-` 前綴），確保「疾病第三幕必須有 `red_flags`」規則實際生效。
- **(4) 縮排修正**：修正第八輪改動行的多餘前導空白。
- **第八輪順帶修改註記**：第八輪亦將 `test_t2_enforce_scene1_requires_red_flags_for_disease` 與 `test_t2_disease_prompt_includes_points_icons_and_red_flags` 內的 `doc_id` 由 `tree-icd-a09` 改為 `icd-a09`，理由為與正式 `page_index_trees` 的 `doc_id` 格式（無 `tree-` 前綴）一致，使疾病規則正確觸發。

### 完整回歸測試結果

指令：
```bash
cd /home/hsuyungfeng/DevSoft/clinicbrain-wt-p72 && /home/hsuyungfeng/DevSoft/clinicbrain/.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_visual_*.py tests/test_harness_optimizer.py tests/test_admin_api.py tests/test_refresh_video_cache_salt.py
```

結尾輸出：
```text
=========================== short test summary info ============================
FAILED tests/test_visual_assets_real_ir.py::test_approved_only_100_percent_clean
1 failed, 285 passed, 4 warnings in 122.80s (0:02:02)
```
（僅餘允許的既有失敗 `test_approved_only_100_percent_clean`，其餘 285 項全數通過。）

## 第十輪

### 回歸原因與修正（commit `e2a111a` on `phase72-engine`）

- **回歸原因**：第九輪使用 `edit_file` 替換 `caption` 時未帶足夠上下文，導致與帶狀皰疹測試擁有相同臨時字串的足癬測試（`test_f1_e2e_tree73_parse_and_enforce_and_old_ir_compat`）第 2、3 幕也被一併替換成帶狀皰疹文案。
- **修正內容**：只針對 `test_f1_e2e_tree73_parse_and_enforce_and_old_ir_compat` 改回符合足癬（`icd-b353-tinea`）的照護與警訊 `caption`（第 2 幕：透氣鞋襪與不共用拖鞋毛巾；第 3 幕：完成抗黴菌療程與大範圍紅腫或滲液化膿仍須由醫師評估）；`test_round5_nerve_pathway_parse_and_enforce_for_shingles`（帶狀皰疹）維持不變。

### 完整回歸測試結果

指令：
```bash
cd /home/hsuyungfeng/DevSoft/clinicbrain-wt-p72 && /home/hsuyungfeng/DevSoft/clinicbrain/.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_visual_*.py tests/test_harness_optimizer.py tests/test_admin_api.py tests/test_refresh_video_cache_salt.py
```

結尾輸出：
```text
=========================== short test summary info ============================
FAILED tests/test_visual_assets_real_ir.py::test_approved_only_100_percent_clean
1 failed, 285 passed, 4 warnings in 122.47s (0:02:02)
```
（僅餘允許的既有失敗 `test_approved_only_100_percent_clean`，其餘 285 項全數通過。）
