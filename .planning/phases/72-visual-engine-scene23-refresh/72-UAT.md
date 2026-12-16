# Phase 72 UAT（Claude，2026-12-16 18:20）

**結論：FAIL，不合併。** 分支 `phase72-engine`（worktree `clinicbrain-wt-p72`，HEAD `255cdd6`）維持隔離；正式 `main` 停在 `8d41eea`。

## 通過的項目（有證據）
| 項目 | 證據 |
|---|---|
| 第二場景文字卡＋SVG 圖示 | 截圖 `screens/render_a09_gastroenteritis_s2.png` 等，Claude 看圖確認 |
| 第三場景紅色警訊卡置頂、不被遮擋 | `render_*_s3.png`（腸胃炎、癬、帶狀皰疹），Claude 看圖確認 |
| 帶狀皰疹第一場景 nerve_pathway（神經節＋單側皮節） | `render_b029_herpes_zoster_s1.png`，Claude 看圖確認；小瑕疵：「單側胸腹皮節」標籤被字幕框遮住一半 |
| 舊 IR 相容（約 400 張既有卡片不受影響） | 5 支已核准動畫（雷射、病理機轉、光療、處置、手術）以 `8d41eea` 與新引擎各渲染一次：引擎雜湊不同，但 mp4 **逐位元相同**，SSIM 15 格皆為 1.000000 |
| 疾病草稿可產生 | 副本 DB 上 tree 73 由 Claude 實跑 ok；tree 75 由 agy 第五輪實跑 ok |
| 快取紀錄更新腳本 | `scripts/refresh_video_cache_salt.py`，3 測試通過；正式資料預演 406 份 meta：update 3、new_feature 4、stale 399（stale 為 12/15 `9dbe116` 引擎改版造成，原本就需重新渲染） |

## 不通過的項目（阻斷）
Claude 在 worktree 重跑 `pytest tests/test_visual_phase72_scene23.py tests/test_visual_reject_reasons.py tests/test_visual_scene1_rules.py tests/test_refresh_video_cache_salt.py` → **9 failed, 16 passed**：
1. `test_visual_reject_reasons.py::test_t5_reject_requires_reason_code_422_and_saves_metadata`：`AttributeError: 'VisualRejectRequest' object has no attribute 'action'`。**這是真正的程式錯誤**：審核頁單筆駁回會讓後端報錯。
2. `test_visual_phase72_scene23.py` 4 項失敗：`test_t2_enforce_scene1_requires_red_flags_for_disease`、`test_t2_disease_prompt_includes_points_icons_and_red_flags`（提示詞中仍有 points，可能是測試本身的問題）、`test_f1_e2e_tree73_parse_and_enforce_and_old_ir_compat`、`test_round5_nerve_pathway_parse_and_enforce_for_shingles`（回傳 None）。agy 各輪回報的「通過」在目前 HEAD 無法重現。
3. `test_visual_scene1_rules.py` 4 項失敗：規則依計畫改變（帶狀皰疹改 nerve_pathway、警訊改為 `params.red_flags`），但舊測試沒有同步更新，需要改成新的預期。

## 流程紀錄
- Hermes 測試未完成：派工要求「跑瀏覽器測試前確認沒有其他 Chromium 行程」，但系統有一個開機常駐的 chromedriver 與 headless Chromium（非本 phase），導致 Hermes 無限等待。這是 Claude 派工指令寫得太死造成的；之後應改成只檢查 clinicbrain 相關的渲染行程（ffmpeg、video_queue）。
- 瀏覽器、回歸測試（批次 2、3）因批次 1 已阻斷而未重跑。

## 合併前必須完成
1. 修正上面 9 個失敗，並在**目前 HEAD** 一次跑完批次 1–3 全數通過（既有失敗 `test_approved_only_100_percent_clean`、`test_clinic_faq_approval_never_creates_general_rows` 除外）。
2. 合併後才執行 `refresh_video_cache_salt.py --apply`。

---

# UAT 追加核對（Claude，2026-12-16 18:30）— 第八～十輪

**對象**：worktree `clinicbrain-wt-p72`、branch `phase72-engine`、HEAD `e2a111a`（未 push、未 merge；正式 `main` 仍停在 `8d41eea`）。

**結論：上方「不通過的項目（阻斷）」9 項測試失敗已全部解除**，但本節只涵蓋測試層面，未重跑瀏覽器與渲染項目，合併與否由使用者決定。

## 一、Claude 獨立重跑（非引用 agy 數據）

```bash
cd /home/hsuyungfeng/DevSoft/clinicbrain-wt-p72 && /home/hsuyungfeng/DevSoft/clinicbrain/.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_visual_*.py tests/test_harness_optimizer.py tests/test_admin_api.py tests/test_refresh_video_cache_salt.py
```

```text
FAILED tests/test_visual_assets_real_ir.py::test_approved_only_100_percent_clean
1 failed, 285 passed, 4 warnings in 124.31s (0:02:04)
```

僅餘允許的既有失敗 `test_approved_only_100_percent_clean`，與 agy 第十輪回報一致（285 passed）。

## 二、逐項核對

| 項目 | 結論 | 證據 |
|---|---|---|
| 1. `VisualRejectRequest` 無 `action` 屬性之程式錯誤 | **PASS** | commit `e004e97`、`b8e3210` 移除誤置的 `req.action`；`test_visual_reject_reasons.py` 全數通過（含於 285 內） |
| 2. `test_visual_phase72_scene23.py` 4 項失敗 | **PASS** | 8/8 通過；核心路徑 `parse_and_build_tree_ir` → `enforce_scene1` 於兩個 e2e 測試皆回傳 `ok` |
| 3. `test_visual_scene1_rules.py` 4 項失敗 | **PASS** | commit `981e1ec` 同步新規則預期，全數通過 |
| 4. 修正手法未放寬驗證規則 | **PASS** | `git diff bba8bfd..HEAD -- src/` 僅觸及 `src/web/static/`（前端），`src/visual/autodraft.py`、`autodraft_ir.py`、`ir.py` 自第八輪起未再變動 |
| 5. 斷言未被刪改 | **PASS** | 比對測試檔引入點 `bba8bfd` 與 HEAD 的 `assert` 清單：原 7 條全數保留，僅新增 13 條，無刪除或弱化 |
| 6. 第八輪根因陳述正確性 | **FAIL→已更正** | 原稱頂層 `version` 與場景 `id` 為失敗主因有誤。Claude 實測：加回兩鍵 parse 仍回 `ok`（parser 不讀）。真因為缺 `title`／caption < 20 字（`schema_error`）、timeline 缺結語（`forbidden_phrase`）、`organ_system: "skin"` 不在允許清單（`invalid_organ_system`）。第九輪已於 SUMMARY 更正並附實測回傳碼 |
| 7. 測試資料醫學內容對題 | **FAIL→已更正（兩次）** | 第八輪把足癬文案誤抄進帶狀皰疹測試（「抗黴菌療程」）；第九輪修正時又反向把帶狀皰疹文案套進足癬測試（「水泡靠近眼睛」）。第十輪 `e2a111a` 修回，現兩測試文案各自對題 |

## 三、未涵蓋範圍（非本節結論）

- 瀏覽器測試與渲染截圖未重跑，沿用上方 2026-12-16 18:20 的既有證據。
- `refresh_video_cache_salt.py --apply` 仍未執行，依原 UAT 規定須合併後才做。
- 既有失敗 `test_approved_only_100_percent_clean` 未處理（原即列為允許）。

## 四、流程觀察

驗證規則只檢查字數、結語與禁用詞，不判斷醫學內容是否對題，所以第八、九輪兩次文案錯置都能讓測試通過，只能靠人工核對發現。此類測試資料若日後再調整，需逐筆確認主題與文案相符。

## 五、瀏覽器與渲染驗收（Claude，2026-12-16 18:36，HEAD `e2a111a`）

執行前依 PLAN D5 檢查 `pgrep -af 'playwright|chrom|ffmpeg'`：無 clinicbrain 渲染行程；僅有開機常駐的 Firecrawl chromedriver／headless chromium（PID 4396、5286，父行程為 `docker.sh` 與 `node dist/api.js`，非本 phase）。`clinicbrain-video-render` 排程為每日 05:00，執行時段（18:30）不重疊，故未與渲染同時進行（PLAN 已記 12/16 15:46 兩者並行時主機硬當機）。

| 項目 | 結論 | 證據 |
|---|---|---|
| 1. 瀏覽器測試（PLAN 指定三檔） | **PASS** | `pytest tests/test_visual_engine_browser.py tests/test_nextgen_visual_engine.py tests/test_visual_engine_motion.py` → `30 passed in 26.36s`（真實 Playwright） |
| 2. `nerve_pathway` 於 800×510 安全區 | **PASS** | 泛用邊界測試 `test_visual_engine_bounding_boxes_and_safe_zone` 迭代 `BLUEPRINTS` 全部鍵，已含 `nerve_pathway`，u=0/0.5/1 無違規 |
| 3. 舊 UAT 小瑕疵「單側胸腹皮節被字幕框遮住一半」 | **PASS（已修）** | `778516a` 上移座標；Claude 於 HEAD 重新繪製，該標籤 `y2=356`，字幕框文字 `y2=452`，不再重疊。截圖 `screens/uat2_nerve_pathway_e2a111a.png`（原 `render_b029_herpes_zoster_s1.png` 為 17:25 產生，早於 18:10 的修正，已不代表現況） |
| 4. 全站外觀變動：約 400 張既有卡片不受影響 | **PASS** | Claude 以 `8d41eea`（main）與 HEAD 兩版 `visual_engine.js` 各自掛載，對 15 個既有 blueprint 於 u=0/0.5/1 取 SVG `outerHTML` 逐字比對：**15/15 完全相同**；`nerve_pathway` 為 HEAD 新增（16 − 15），屬純增量。此為上次「mp4 逐位元相同」在 HEAD 之再確認 |
| 5. 新功能（第二幕 points／icons、第三幕 red_flags／stage_notes）實際繪製 | **PASS** | 截圖 `screens/uat2_contrast_points_icons_e2a111a.png`（三項文字卡＋SVG 圖示）、`uat2_timeline_redflags_e2a111a.png`（紅色警訊卡置頂、三項警訊完整、stage_notes 顯示於頁首）；console error 為 0；除字幕本身外無安全區違規 |

### 未達成的 PLAN 項目（不影響上述結論，但未交付）

- PLAN §56 要求「新增文字卡、警訊卡、`nerve_pathway` 的繪製測試」。`git diff 8d41eea..HEAD -- tests/` 顯示本分支未新增任何瀏覽器測試檔，新增的皆為單元測試。上述第 2、5 項改由 Claude 於本次 UAT 以手動繪製與量測驗證，但**沒有留下可重複執行的自動化測試**；日後引擎再改動時，這三項不會被 CI 擋下。

### 備註

- 量測時 `text` 元素 `y2 > 411` 的項目僅為字幕（caption）本身與頁碼徽章，屬引擎既有設計（字幕區在安全區下方），非新功能造成的違規。
- 手動繪製所用 timeline 參數需為 `milestones`（非 `steps`）；首次以 `steps` 繪製會靜默落回預設里程碑（「術後初期／微血管長入」等手術用語）。這是參數名稱寫錯所致，非引擎缺陷，但顯示錯誤參數不會報錯，僅會落回預設值。
