# Phase 76 獨立驗收報告（76-TEST.md）

日期：2026-12-18 驗收：Tester（Hermes） 派工：Planner（w8:p2）
受測版本：HEAD `b3dabb775370c288cfeda5430ec5c8765085a856` ＋ 未提交工作樹（Phase 76 變更：10 個修改檔＋8 個新增檔，見 §5 快照）
基準文件：`76-PLAN.md`（v2，APPROVED）、`76-SUMMARY.md`（Executor 自我申報）

---

## 0. 總結論

**條件式 PASS（Phase 76 驗收通過）**

- 76A–76D 契約逐項核對全數 PASS（含原始碼 grep 證據與 76C 降級行為 probe 實測）。
- 派工指定 10 檔回歸：Phase 76 自有測試與相關批次／視覺／合規測試全綠（9 檔 66 passed）；唯二失敗／中斷項（`test_prefect_flows.py` collection 錯誤、`test_end_to_end_review_gate`）經乾淨 HEAD 工作樹對照證實為**既存環境缺口**，與 Phase 76 無關。
- 全量 tests/ 最終閘門：2329 passed、17 failed——17 項全部在乾淨 HEAD 工作樹原樣重現，**零項由 Phase 76 引起**；性質屬「基線 pin 過期／正式內容斷言／測試隔離缺陷」（clinicbrain-ops §四.1 分類之非程式回歸兩類），另立 backlog 待 Planner 裁定。
- 正式庫 `clinic.db`：驗收全程 SHA-256 前後一致（`9a71dea1…e4610f3`，64 字元見 §4），檔級 mtime 未變（2026-12-18 13:04:16，早於驗收窗）——零寫入成立。
- harness_guard：PASS（rc=0）。
- 未重啟 8000 埠服務、未修改任何程式碼、未 commit/push。

---

## 1. 全量回歸測試（safe_pytest_verify.sh）

### 1.1 派工指定 10 檔（首跑）

指令：
```
~/Desktop/scripts/safe_pytest_verify.sh --repo ~/Desktop/clinicbrain --db clinic.db -- \
  tests/test_phase76_nightly_pipeline.py tests/test_phase76_pending_triage.py tests/test_batch_runner.py \
  tests/test_run_nightly_batch_cli.py tests/test_visual_autodraft_nightly.py tests/test_phase74_faq_gap_pipeline.py \
  tests/test_phase75_placeholder_autofill.py tests/test_video_queue_cli_and_batch.py tests/test_prefect_flows.py \
  tests/test_gap_checker.py
```

原始結果：**pytest_exit=2**（collection error，0 個測試執行）

```
ERROR collecting tests/test_prefect_flows.py
tests/test_prefect_flows.py:13: from prefect.testing.utilities import prefect_test_harness
E   ModuleNotFoundError: No module named 'prefect'
Interrupted: 1 error during collection
```

DB post-hash：`9a71dea197a21265c53c473338ba64de48ae3ab20cfff095873c60598e4610f3`（UNCHANGED_OK）
git_tree：UNCHANGED_OK

### 1.2 排除 test_prefect_flows.py 後 9 檔重跑

指令：同 1.1 但移除 `tests/test_prefect_flows.py`。

原始結果：**pytest_exit=1（66 passed, 1 failed）**

唯一失敗：`tests/test_batch_runner.py::test_end_to_end_review_gate`
```
src/pageindex/faq_review.py:336: RuntimeError: REVIEW_PHYSICIAN 未設定，拒絕執行審核狀態變更
```

DB post-hash：`9a71dea197a21265c53c473338ba64de48ae3ab20cfff095873c60598e4610f3`（UNCHANGED_OK）
git_tree：UNCHANGED_OK

### 1.3 失敗項歸屬判定（既存環境缺口，非 Phase 76 回归）

三軌證據：

1. **檔案歸屬**：`git status --short src/pageindex/faq_review.py tests/test_batch_runner.py` 輸出為空——兩檔均未被 Phase 76 修改。`REVIEW_PHYSICIAN` 守門由 commit `25baaad`（2026-12-05）引入，早於本 phase。
2. **乾淨工作樹重現**：`git worktree add --detach <scratch>/wt_head HEAD`（不含 Phase 76 任何變更）＋還原 clinic.db 後重跑 `tests/test_batch_runner.py`：同樣 `1 failed, 13 passed`，同一測試、同一錯誤 → 既存缺陷。
3. **環境變數探针**：设 `REVIEW_PHYSICIAN=QATester` 重跑同一檔案：**14 passed, pytest_exit=0**，DB UNCHANGED_OK → 失敗純為環境變數未設定，非程式碼缺陷。

結論：記 **F-1（既存、非阻塞）**：`test_end_to_end_review_gate` 依賴未宣告的環境變數 `REVIEW_PHYSICIAN`（conftest 與測試檔均未 set），在本機預設環境必失敗。建議另立任務：測試檔內 monkeypatch.setenv 或 conftest 提供預設值。

### 1.4 test_prefect_flows.py 環境缺口（既存）

- `prefect` 未宣告於 `pyproject.toml` 任何依賴群組（dependencies／video／pdf／dev／all 皆無），本 phase 未修改 pyproject.toml。
- 系統 python3 與專案 uv 環境均無 prefect 模組；`~/Desktop/infra/` 目錄存在但無 prefect 環境。
- 該測試檔為既存已提交檔案（last commit `e6c3a0e`，2026-12-14），非 Phase 76 產物。

結論：記 **F-2（既存、非阻塞）**：`test_prefect_flows.py` 在本機環境無法 collection，導致「全量 tests/ 最終閘門」以 pytest_exit=2 中斷。建議：要嘛在 pyproject  declaring prefect（dev extra），要嘛在測試檔開頭加 `pytest.importorskip("prefect")`。

### 1.5 全量 tests/ 最終閘門

**跑法 A（派工原樣 `-- tests/`）**：pytest_exit=2——同 §1.4，`test_prefect_flows.py` collection 錯誤中斷全量（1 error in 2.74s）。DB UNCHANGED_OK。

**跑法 B（`-- tests/ --ignore=tests/test_prefect_flows.py`，排除既存缺口檔）**：

原始結果：**pytest_exit=1（2329 passed, 17 failed, 15 skipped in 386.54s）**

DB post-hash：`9a71dea197a21265c53c473338ba64de48ae3ab20cfff095873c60598e4610f3`（UNCHANGED_OK）；git_tree：UNCHANGED_OK。

17 項失敗明細與 HEAD 對照歸屬（乾淨 HEAD 工作樹 `wt_head` 跑同 11 檔：**24 failed, 50 passed**，DB UNCHANGED_OK）：

| # | 失敗測試 | HEAD 重現 | 分診 |
| :--- | :--- | :--- | :--- |
| 1–5 | test_phase12_acceptance.py::test_01…test_05 | ✓ 全部 | 基線 pin 過期：DB 雜湊守門基準 `8268077…24ca5` 早於現行 `9a71dea…10f3`（夜間排程合法寫入，驗收前即過期） |
| 6 | test_phase22_e2e_acceptance.py::test_db_sha256_unmodified | ✓ | 同上（同一過期基準 pin） |
| 7 | test_nightly_systemd_templates.py::test_nightly_service_template | ✓ | WorkingDirectory 機器路徑差異（模板值 `/home/hsuyungfeng/DevSoft/clinicbrain` ≠ 本機 REPO_ROOT）＋同一過期 DB 基準 |
| 8–10 | test_icd10_primary_care.py（3 項） | ✓ 全部 | 正式內容斷言漂移：`icd-b029-herpes-zoster` blueprint 已改 `nerve_pathway`、`organ_label` 鍵缺失——測試 pin 未隨內容更新 |
| 11 | test_nightly_full_schedule_e2e.py::…lifecycle | ✓ | 測試隔離缺陷：正式庫 114 筆 pending 洩入「總筆數：1 筆」斷言 |
| 12 | test_faq_review_soap.py::test_list_faqs_filter_by_source_type | ✓ | 測試隔離缺陷：正式庫 50 筆 llm_generated FAQ 使 `len==0` 斷言失敗（未用測試專屬鍵過濾，AGENTS.md §2.1 已知模式） |
| 13 | test_faq_review_gate.py::test_faq_review_query_helpers | ✓ | 同上：fixture `zz-gate-h1` 未在 pending 列表（115 筆 pending 分頁稀釋） |
| 14 | test_review_faq_cli.py::test_cli_list_subcommand | ✓ | 同上：`zz-cli-l1` 不在前 50 筆分頁內 |
| 15 | test_real_llm_batch.py::test_real_llm_faq_generation | ✓ | 正式內容斷言：未核准 FAQ 被 consult_general 命中（status=answered） |
| 16–17 | test_visual_assets_deep_audit.py／test_visual_assets_real_ir.py | ✓ | 正式內容漂移：批准資產 408 ≠ pin 398；`tree-icd-h6690-otitis-media` 器官配對錯配 |

**歸屬結論**：17 項全部在不含 Phase 76 變更的乾淨 HEAD 工作樹原樣重現 → **零項由 Phase 76 引起**。HEAD 對照跑另多 5 項失敗（test_set_review_status_edge_cases、test_review_faq_approve_soap_distilled、test_review_rerun_does_not_reset_approved、test_cli_approve_reject_reset_lifecycle、test_cli_approve_general_warning_enforcement），錯誤全部為同一 `REVIEW_PHYSICIAN 未設定` RuntimeError（日誌共 14 處命中）——即 F-1 同源：主樹全量跑中因 `test_admin_api.py:15` 模組層 `os.environ.setdefault("REVIEW_PHYSICIAN", …)` 洩漏而通過，HEAD 對照跑未含 test_admin_api.py 故暴露。此為**跨檔 env 污染**（記 F-5），非產品差異。

---

## 2. 76A–76D 契約核對（原始碼＋行為探針）

### 76A 夜間全自動管路＋統一 Qwen4 — **PASS**

| 契約點 | 證據 | 判定 |
| :--- | :--- | :--- |
| BatchConfig 預設維持 | `src/batch/runner.py:83` `enable_visual_autodraft=False`、`:74` `skip_video_render=True`、`:84` `max_visual_autodraft=5` | PASS |
| visual_reserved_seconds | `runner.py:85` 預設 600.0；`:177-179` 實際保留值 `min(600, time_budget*0.25)`，disabled 時 0.0 | PASS |
| llm_budget_exhausted / pre_visual_budget_reached | `runner.py:175` 方法定義；`:170` 欄位；前置階段檢查與設定於 `:459/:469/:554/:562/:609/:619` | PASS |
| BatchStage.always_run | `runner.py:189` 預設 False；`:835` `video_render` 設 `always_run=True`；`:875` 早退時跳過非 always_run 階段 | PASS |
| gap_check 前置 | `runner.py:822-826` `_BATCH_STAGES` 顺序：`gap_check`（:825）在 `plan_faq`（:826）之前 | PASS |
| get_active_model_id | `src/pageindex/llm_client.py:172` `def get_active_model_id(base_url: Optional[str] = None) -> Optional[str]` | PASS |
| 移除 Ornith 硬編碼 | `reel_script.py:186-188` 改呼叫 `get_active_model_id()`；`:194` `"model": model_id`（動態）；全檔無 `"model": "Ornith-1.5-35B"` 字典值（僅 docstring 文字提及）；離線降級 `source="fallback"`（:181） | PASS |
| CLI 三旗標 | `scripts/run_nightly_batch.py:130` `--enable-video-render`、`:141` `--enable-visual-autodraft`（相容保留）、`:146` `--disable-visual-autodraft`；`--max-visual-autodraft` 預設 5 | PASS |
| prefect_flows 預設不變 | `src/batch/prefect_flows.py:120/:282` 預設 `False`，git status 未修改 | PASS |

### 76B pending 綠黃分流 — **PASS**

| 契約點 | 證據 | 判定 |
| :--- | :--- | :--- |
| R1 validate_single_faq 旗標 | `src/visual/triage.py:94-97` 固定 `check_dosage=True, require_doctor_warning=True`；測試 `test_faq_triage_calls_validate_with_strict_flags` 以 spy 驗證呼叫簽章 | PASS |
| 0–1 對齊門檻（B3） | `triage.py:10` 引用 `harness_optimizer.ALIGNMENT_THRESHOLD`；`:78-81` `green iff compliance_ok and raw >= 0.85`；輸出 `alignment_score_raw`（0–1 float）＋`alignment_score`（0–100 int）（:86-87） | PASS |
| 邊界測試 | `test_phase76_pending_triage.py`：0.84→yellow、0.85→green、0.95+neg_hits>0→yellow、0.95+validate_ir 失敗→yellow；FAQ 六種黃燈（劑量句/缺警訊/簡體/價格/禁詞/過短）全覆蓋 | PASS |
| API 篩選 | `visuals.py:48` 與 `faq_review.py:49` 均支援 `triage=all\|green\|yellow`＋`triage_counts` 回傳 | PASS |
| 前端新增段零 innerHTML | `git diff src/web/static/app.js \| grep '^+' \| grep -c innerHTML` = **0**；既存 6 處 innerHTML（:1402-1464，SOAP 舊碼）未被本次 diff 觸及 | PASS |
| 確認對話框 | `app.js:349-350`：`window.confirm` 含總筆數＋前 15 筆題目摘要＋「...等共 N 筆」；`:358/:2281` 核對回應 `success_count` 才回報成功 | PASS |

### 76C 動畫雙軌升級 — **PASS（含 2 項觀察）**

| 契約點 | 證據 | 判定 |
| :--- | :--- | :--- |
| visual_engine.js 拋光 | `easeOutExpo`（:63）、`easeInOutCubic`（:67）、`subtitleSafeY`（:71） | PASS |
| video_remotion 模板 | `package.json` 鎖定 remotion/@remotion/cli `4.0.242`（無 ^/~）；`.gitignore` 含 `node_modules/`、`out/`、`dist/`、`.remotion/`；`src/Root.tsx` registerRoot；`ClinicExplainer.tsx` 含固定免責聲明與 `https://doctor-toolbox.com/` CTA | PASS |
| 預設 legacy 零回歸 | `video_queue.py:213` 預設 `legacy` | PASS |
| 降級行為探針（實測） | 獨立 probe 腳本（scratch，不寫 repo）：node_modules 不存在時呼叫 `_try_render_remotion` → log `remotion_unavailable_fallback_legacy`、回傳 False、未產出 MP4 → `render_asset_to_video` 續走 legacy 路徑 | PASS |
| CLI 失敗降級 | `video_queue.py:192` rc≠0 或無產出檔 → warning＋False；`:196` 例外 → warning＋False（靜態核對；probe 僅實測缺依賴路徑） | PASS（靜態） |

觀察項（非阻塞）：
- **F-3**：`tests/` 全樹 grep `remotion` 零命中——76C 降級路徑無自動化測試涵蓋（本次以手工 probe 補驗）。建議補測試。
- **F-4**：`video_remotion/package.json` 的 `build`/`render` script 指向 `src/index.ts`，但實際入口為 `src/Root.tsx`（`video_queue.py` 的 npx 呼叫正確使用 `src/Root.tsx`）。產品路徑不受影響，但使用者若直接 `npm run render` 會失敗。建議修正 script 路徑。

### 76D 副本庫 A/B 腳本 — **PASS（靜態核對）**

| 契約點 | 證據 | 判定 |
| :--- | :--- | :--- |
| 隔離副本庫 | `scripts/eval_phase76_qwen4_ab.py:36` `tempfile.TemporaryDirectory(prefix="clinic_p76_ab_")`；`:40` 經 `clinic_db_dump.py restore --dump db/clinic_dump.sql --out <tmp>/...` 建立 | PASS |
| 正式庫零寫入驗證 | `:34` 前置 SHA-256、`:81` 後置 SHA-256、`:84` 比對輸出 UNCHANGED_OK/CHANGED_ERROR | PASS |
| 5 題挑選 | `:48-56` 由 `visual_assets` 取最新 50 筆，經 `classify_visual_triage` 排序（黃燈優先、低分優先）取前 5 | PASS |

註：本腳本需本地 LLM 推論（Qwen4）且會產出對照報告檔，派工限制「只讀驗收」，故未實跑端到端；隔離機制以靜態核對＋腳本碼審查驗證。

---

## 3. 安全護欄（harness_guard）

指令：`python3 ~/Desktop/scripts/harness_guard.py --repo ~/Desktop/clinicbrain --check-git --check-phi-hash`

結果：**PASS（guard_rc=0）**「未發現紅線違規」，掃描 10 個異動檔案。
untracked 9 項（Phase 76 產物 7 項＋既存資料檔 2 項）；另見 §5 關於 QA 自身側寫 `uv.lock` 的清理紀錄。

---

## 4. 正式庫 clinic.db 零寫入驗證

| 時間點 | SHA-256 |
| :--- | :--- |
| 驗收前（pre） | `9a71dea197a21265c53c473338ba64de48ae3ab20cfff095873c60598e4610f3` |
| 1.1 首跑後 | 同上（UNCHANGED_OK） |
| 1.2 九檔重跑後 | 同上（UNCHANGED_OK） |
| 1.3 環境變數探针後 | 同上（UNCHANGED_OK） |
| 全量跑法 A 後 | 同上（UNCHANGED_OK） |
| 全量跑法 B（2346 測試）後 | 同上（UNCHANGED_OK） |
| HEAD 對照跑後 | 同上（UNCHANGED_OK，worktree 內副本） |
| **收尾最終 hash** | `9a71dea197a21265c53c473338ba64de48ae3ab20cfff095873c60598e4610f3` |

收尾檔級證據：`stat clinic.db` mtime 仍為 `2026-12-18 13:04:16.737687435 +0800`（早於本次驗收窗開始）——整個驗收窗（含全量 2346 測試）正式庫檔級零寫入，雜湊＋mtime 雙軌同符。

---

## 5. 工作樹快照與 QA 自身側寫清理

- 驗收開始時 `git status --short`：10 個修改檔（M）＋8 個 untracked（??）——與 Phase 76 產物清單一致，無其他 agent 檔案被觸碰。
- 所有 safe_pytest_verify.sh 跑次 `git_tree=UNCHANGED_OK`。
- **QA 自身側寫**：Tester 執行 `uv run` 探针時於 repo 根生成 `uv.lock`（mtime 2026-12-18 14:34:53，驗收窗內、非 Phase 76 產物、非驗收前存在）。已依慣例移入 trash 還原工作樹（見 §7 收尾證據）。
- 歸屬分診用 worktree（`wt_head`）已於收尾移除。

---

## 6. 失敗／觀察項清單

| 編號 | 嚴重度 | 歸屬 | 項目 | 建議 |
| :--- | :--- | :--- | :--- | :--- |
| F-1 | 中 | 既存（25baaad，2026-12-05） | `test_end_to_end_review_gate` 依賴未宣告環境變數 `REVIEW_PHYSICIAN`，預設環境必失敗（乾淨 HEAD 工作樹可重現）；全量跑中僅因 F-5 污染而佯裝通過 | 測試檔/conftest 補 setenv；另立任務，不計入 Phase 76 |
| F-2 | 中 | 既存 | `test_prefect_flows.py` 因 prefect 未安裝且未宣告而 collection 失敗，全量閘門中斷 | pyproject 加 dev extra 或測試檔加 importorskip |
| F-3 | 低 | Phase 76 | 76C remotion 降級路徑無自動化測試（本次手工 probe 補驗通過） | 補降級路徑單元測試 |
| F-4 | 低 | Phase 76 | `video_remotion/package.json` script 指向不存在的 `src/index.ts`（實為 `src/Root.tsx`） | 修正 script 路徑；產品路徑（video_queue.py npx 呼叫）不受影響 |
| F-5 | 中 | 既存 | `tests/test_admin_api.py:15` 模組層 `os.environ.setdefault("REVIEW_PHYSICIAN", …)` 未還原，collection 階段即洩漏至全 process——掩護 F-1 類失敗，且使測試結果依賴檔案執行順序 | 改 monkeypatch fixture；另立任務 |
| F-6 | 低 | 既存（backlog 群） | 全量 17 項失敗（§1.5 表）：基線 pin 過期 6 項、機器路徑差異 1 項（nightly_systemd_templates）、正式內容斷言漂移 6 項、測試隔離缺陷 4 項——全部 HEAD 可重現，零項與 Phase 76 相關 | 另立「測試基線更新」backlog 由 Planner 裁定批次處理 |

---

## 7. 收尾證據

1. **worktree 移除**：`git worktree remove --force <scratch>/wt_head` 已執行，`git worktree list` 僅剩主工作樹。
2. **uv.lock 側寫清理**：Tester 的 `uv run` 探针於 repo 根生成 `uv.lock`（mtime 14:34:53，驗收窗內、非 Phase 76 產物）——已移入 `~/.hermes/cache/scratch/p76_qa/trash/`（可還原，未 rm）。
3. **工作樹還原驗證**：收尾 `git status --short` ＝ 10 個 M ＋ 8 個 ??（＋本報告檔，位於既有 untracked phase 目錄內），與驗收開始時快照一致，無平行 agent 檔案被觸碰。
4. **正式庫最終狀態**：SHA-256 `9a71dea197a21265c53c473338ba64de48ae3ab20cfff095873c60598e4610f3`（與 pre-hash 相同）、mtime `2026-12-18 13:04:16`（未變）——零寫入雙軌證據成立（§4）。
5. **服務狀態**：未重啟 8000 埠服務；未修改任何程式碼／測試／設定檔；未 commit/push。所有 QA 產物（日誌、probe、worktree、trash）皆落在 `~/.hermes/cache/scratch/p76_qa/`。

---

## 8. 驗收環境備註

- 測試執行器：`safe_pytest_verify.sh`（uv run --frozen --no-sync pytest，清除 venv 污染變數）
- 所有測試輸出存於 `~/.hermes/cache/scratch/p76_qa/`（pytest_focus.log、pytest_focus9.log、pytest_batchrunner_env.log、pytest_head_batchrunner.log、probe_remotion_fallback.py 等）
- 未重啟 8000 埠服務；未修改任何程式碼；未 commit/push；probe 與 worktree 皆落在 scratch