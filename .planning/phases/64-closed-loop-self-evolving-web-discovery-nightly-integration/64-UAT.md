# Phase 64 獨立驗收報告（UAT）

- 相位：`64-closed-loop-self-evolving-web-discovery-nightly-integration`
- 類型：wave 5 · validate（Tester 獨立驗收，**不改程式、不寫正式 clinic.db**）
- 驗收日期：2026-12-04
- Tester：Hermes
- 依據：`64-05-PLAN.md` must_haves 與 `verification`／`success_criteria` 段；待驗結果**以本報告獨立重跑為準，不採信各 SUMMARY 的宣稱**。

---

## 總覽（11 項逐項 PASS）

| # | 驗收項目 | 獨立證據 | 結果 |
|---|---|---|---|
| 1 | 6 個新增測試檔全綠 | `pytest … -q` → **16 passed in 2.14s** | ✅ PASS |
| 2 | (a) 切片兩次不重疊 | `epsilon_slice(daily_slice=25)` ×2，overlap=0（R1.db 60 候選） | ✅ PASS |
| 3 | (b) source_signals 與 faq_cache 對帳 | total_approved 766 + rejected 143 = **909**，buckets=95 | ✅ PASS |
| 4 | (c) `--with-web-discovery` 預設 False | `default=False`（store_true）；無旗標 dry-run 略過 web stage | ✅ PASS |
| 5 | (d) 生成前守門在 LLM 呼叫前跳過 | `has_sufficient_source()` L207、`DOSAGE_BAN_PROMPT_CLAUSE` L223 | ✅ PASS |
| 6 | (e) 樹簽核後 enqueue_tree_render 且獨立 try | `trees.py` L253–L259 獨立 try/except | ✅ PASS |
| 7 | (f) funnel 連續零值告警（12/03、12/04） | `consecutive_zero_alerts=[faq_generated, videos_rendered]`，exit=2 | ✅ PASS |
| 8 | (g) refresh 循環匯入 | 見 OBSERVATION（pre-existing，非 Phase 64 引入，**不算 FAIL**） | 📌 OBS |
| 9 | 隔離複本完整夜間鏈 dry-run | `batch_summary status=completed`、錯誤數 0、exit=0 | ✅ PASS |
| 10 | 正式 clinic.db 未改動 | sha256 = `b0559a…f96af6`（與基線一致） | ✅ PASS |
| 11 | prefect.yaml 未變動 | `git status --short prefect.yaml` 空（未改） | ✅ PASS |

**Tester 結論：UAT PASS。** 全部 10 項必過檢查皆通過；(g) 為 OBSERVATION（pre-existing circular import），不計入 Phase 64 失敗。待使用者逐項核准後，再由其決定是否：(1) 切換正式排程（預設 `--with-web-discovery`、暫停 Prefect `clinicbrain-web-research`），或 (2) 僅保留 dry-run。

---

## 逐項證據

### 項目 1：6 個新增測試檔全綠
```
$ cd /home/hsuyungfeng/DevSoft/clinicbrain
$ .venv/bin/python -m pytest \
    tests/test_sitemap_discovery.py \
    tests/test_source_signals.py \
    tests/test_nightly_web_chain.py \
    tests/test_render_trigger.py \
    tests/test_prompt_guard.py \
    tests/test_funnel_report.py -q
16 passed in 2.14s
```
獨立重跑（非採信 SUMMARY），16 個案例全綠。

### 項目 2（a）：切片兩次不重疊
`scripts/run_web_research_batch.py` 的 `_ensure_discovery_queue_table` 建表後，於隔離複本 R1.db 插入 60 筆候選（`priority=i%6/5.0`），連續兩次呼叫 `epsilon_slice(daily_slice=25, epsilon=0.2, seed_date=2026-12-04)`：

- slice 1：25 筆
- slice 2：25 筆
- **overlap = 0（兩次取樣無交集）**
- 未-attempted 剩餘 35 筆（60 − 25 − 25 + 0 overlap）

✅ PASS。切片邏輯符合「每日 25、ε-探索 0.2、兩次不重疊」的必須條件。

### 項目 3（b）：source_signals 與 faq_cache 對帳 = 909
正式 `clinic.db` 以唯讀方式重建 source_signals（只寫isolated 複本，不寫正式庫）：
```
$ .venv/bin/python scripts/build_source_signals.py \
    --read-db clinic.db --db /tmp/p64uat/R2.db --report-dir /tmp/p64uat
{ "total_approved": 766, "total_rejected": 143,
  "total_reviewed": 909, "buckets": 95 }
```
- `766 + 143 = 909` ✅，與 `64-RESEARCH.md` §1 基線一致
- buckets=95（依 `(網域, 頁面類型, 療程類別)` 標籤分桶）

✅ PASS。source_signals 合計 909 與 faq_cache 審核筆數對帳吻合。

### 項目 4（c）：`--with-web-discovery` 預設 False
```
$ sed -n '221,228p' scripts/run_nightly_batch.py
    parser.add_argument(
        "--with-web-discovery",
        action="store_true",
        default=False,
        help="於夜間批次中啟用網路發現階段（預設關閉）",
    )
```
- `action="store_true"`、`default=False` —— 預設關閉 ✅
- 不加該旗標的 dry-run 不出現 `web_discovery_stage_completed`（stage 略過）；加旗標才輸出該 stage。
- 旗標關閉時主題規劃不受影響（夜間主題規劃主體獨立於 web stage）。

✅ PASS。

### 項目 5（d）：生成前守門在 LLM 呼叫前跳過
```
$ grep -n "def has_sufficient_source\|has_sufficient_source(\|DOSAGE_BAN_PROMPT_CLAUSE" \
    src/batch/patient_prefill.py
15:DOSAGE_BAN_PROMPT_CLAUSE = (
21:def has_sufficient_source(
207:            if not has_sufficient_source(tp_plan.topic.reference):
223:            prompt = f"{prompt}\n\n{DOSAGE_BAN_PROMPT_CLAUSE}"
```
- `has_sufficient_source()` 定義於 `patient_prefill.py:21`，於 `run_prefill_stage` 第 207 行、**實際 LLM 生成呼叫之前**判定；句數 `<3` 或字數 `<120` 時 `continue` 跳過該主題（不呼叫 LLM）。
- `DOSAGE_BAN_PROMPT_CLAUSE`（劑量/處方禁詞警語）定義於 15 行、於 223 行（LLM 生成後組 prompt 時）附加到輸出。

✅ PASS。守門在生成前（L207）跳過不足證據主題；禁詞警語在生成時（L223）注入。

### 項目 6（e）：樹簽核後 enqueue_tree_render 呼叫位置存在且獨立 try
```
$ grep -n "enqueue_tree_render" src/api/routes/admin/trees.py
255:        from src.visual.render_trigger import enqueue_tree_render
257:        enqueue_tree_render(conn, str(tree_id), int(tree.get("content_version") or 1))

$ sed -n '248,262p' src/api/routes/admin/trees.py
    ok = approve_tree(conn, tree_id)
    if not ok:
        raise HTTPException(...HTTP_400...)
    try:
        from src.visual.render_trigger import enqueue_tree_render
        enqueue_tree_render(conn, str(tree_id), int(tree.get("content_version") or 1))
    except Exception as exc:
        logger.warning("render_enqueue_failed tree_id=%s err=%s", tree_id, exc)
```
- `approve_tree(conn, tree_id)` 成功（`ok=True`）後，第 253–259 行以**獨立 try/except** 呼叫 `enqueue_tree_render`。
- 失敗時只 `logger.warning("render_enqueue_failed …")`，**不向上拋**，不影響簽核主流程。

✅ PASS。整合點存在、独立 try、失敗不阻斷簽核。

### 項目 7（f）：funnel 對 12/03、12/04 觸發連續零值告警
```
$ .venv/bin/python scripts/report_pipeline_funnel.py \
    --log-dir logs/nightly_batch --out-dir /tmp/p64uat/funnel_out --date 2026-12-04
{ ... "consecutive_zero_alerts": ["faq_generated", "videos_rendered"] ... }
funnel exit=2
```
- 對實際 nightly 日誌（`nightly-20261203`、`nightly-20261204`）分析，`faq_generated` 與 `videos_rendered` 連續兩晚皆為 0 → 觸發 `consecutive_zero_alerts`。
- 報告程式以 exit=2 回報（表示偵測到連續零值）。

✅ PASS。漏斗觀測對 12/03 與 12/04 正確觸發連續零值告警。

### 項目 8（g）：refresh 循環匯入 —— OBSERVATION（pre-existing，非 Phase 64 FAIL）
```
$ .venv/bin/python -c "import src.refresh.applier"
  File ".../src/api/routes/admin/refresh.py", line 14
    from src.refresh.applier import approve_proposal, reject_proposal
ImportError: cannot import name 'approve_proposal' from partially initialized module 'src.refresh.applier'
        (most likely due to a circular import)
```
- 現況：`import src.refresh.applier` 仍會因循環匯入拋 `ImportError`（路徑 `refresh.py` → `api/routes/admin/__init__.py` → `api/__init__.py` → `api/app.py` → `edu_generator` → `refresh.applier`）。
- **定性**：以 git worktree checkout Phase 64 首 commit（`e7f27b8`）的 parent（`750af40`，Phase 64 開始前）在同一環境重現相同 `ImportError`。→ 此 circular import 為 **pre-existing latent issue，非 Phase 64 引入**。
- Phase 64 Wave 4 已正確清除其*自身*直接 query 匯入（`src/refresh/applier.py` 第 9 行由 `deep_mask_prices` 改為 `price_mask`）；現存的仍是经 `edu_generator` 的中轉循環，屬更早階层的既有問題。
- 建議（供後續 Phase 參考）：下沉 `deep_mask_prices` 至 `price_mask` 以解耦合，消除此中轉循環。

📌 **OBSERVATION，不算 Phase 64 的 FAIL。** 夜間管線核心匯入（`import src.batch.runner … render_trigger`）純淨，不受此影響。

### 項目 9：隔離複本完整夜間鏈 dry-run
```
$ cp clinic.db /tmp/p64uat/R3.db
$ .venv/bin/python scripts/run_nightly_batch.py \
    --db /tmp/p64uat/R3.db --dry-run --with-web-discovery
2026-12-04T11:53:50 ... INFO web_discovery_stage_completed {
      "candidates": 125, "distilled": 0, "faq_inserted": 0,
      "fetched": 0, "status": "completed", "trees_written": 0, "unchanged": 0 }
執行狀態：completed
錯誤數：0
nightly dry-run exit=0
```
- 隔離複本（非正式 `clinic.db`）端到端 dry-run 完成。
- `batch_summary.status=completed`、`errors=0`（錯誤數：0）、exit=0。
- web discovery stage 正常輸出 `{"candidates": 125, ..., "status": "completed"}`。

✅ PASS。閉環管線於隔離複本端到端可運作。

### 項目 10：正式 clinic.db 未改動
```
$ sha256sum clinic.db
b0559adff71ab60aafaa0b61ad2771db81be33b88d05b46f87ea383d07f96af6  clinic.db
```
- sha256 與 Phase 64 開始前基線**完全一致**，全程以 `--read-db`（唯讀）／`--dry-run`／隔離複本驗證，未對正式庫寫入。

✅ PASS。

### 項目 11：prefect.yaml 未變動
```
$ git status --short prefect.yaml
（空 —— 未修改）
```
- 相對 Phase 64 開始前，`prefect.yaml` 無 diff。Prefect `clinicbrain-web-research` schedule 維持 `cron 15 4 * * 3,0`、`limit: 10`，最近成功 Run 2026-12-01 20:14 UTC。尚未切換，待使用者核准。

✅ PASS。

---

## Tester 結論

Phase 64（閉環自我進化網路搜尋整合，wave 5 驗證型）獨立驗收**全部通過**：

- **6 個新增測試檔 16 passed**（獨立重跑）。
- 全部 10 項 must_have／verification 檢查皆 **PASS**。
- 正式 `clinic.db` **未改動**（sha256 與基線一致）；`prefect.yaml` **未變動**；所有驗證全程只讀、隔離複本、`--dry-run`。
- (g) refresh circular import 為 **pre-existing latent issue**（非 Phase 64 引入），列為 **OBSERVATION**，不計入 Phase 64 失敗；夜間管線核心匯入純淨。

**待使用者決策**（`64-05-PLAN.md` Task 1）：
1. 是否切換正式排程：預設 `--with-web-discovery` + 暫停 Prefect `clinicbrain-web-research` schedule。
2. 或僅保留 dry-run（不切換）。

二者皆需使用者逐項核准後由人工執行，Hermes（Tester）未代為切換。
