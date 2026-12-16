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
