# 64-UAT：來源擴充與每日抓取排程 — 獨立驗收報告（Hermes tester）

- **作者**：Hermes（tester）
- **日期**：2026-12-01
- **角色**：僅驗不改（只讀驗證，未呼叫外部網站、未改程式或資料、未 commit、未改排程）
- **計畫**：`.planning/phases/64-source-expansion-daily-fetch/64-PLAN.md` §4 A1–A7
- **驗收環境**：`/home/hsuyungfeng/DevSoft/clinicbrain`，branch `chore/nhi-pilot-cn-backup`
- **Python**：`.venv/bin/python3`（3.12.13），pytest 9.2.0

---

## 驗收結果總表

| ID | 條件 | 結果 | 證據 |
|----|------|------|------|
| A1 | 白名單 `review_status != approved` 之來源，抓取函式拒絕並回傳明確錯誤 | **PASS** | `test_allowlist_rejects_non_approved` PASSED；`policy.py:100-104` 拋 `PolicyError(reason="not_approved")` |
| A2 | `DAILY_FETCH_CAP` 預設 30；當日抓取量不超過 cap | **PASS** | `test_daily_fetch_cap_default` PASSED；`daily_fetch.py:16`、`daily_fetch.py:45-47` |
| A3 | 背壓邊界：待審 29→可抓、30→0、31→0 | **PASS** | `test_backpressure_boundaries` PASSED；`daily_fetch.py:43` |
| A4 | dry-run 不發任何網路請求（mock 呼叫次數 0） | **PASS** | `test_dry_run_makes_zero_network_calls` PASSED；`daily_fetch.py:93` |
| A5 | 真值檔 SHA-256 與執行前相同；clinic.db 未被修改 | **PASS** | pytest 前/後 triple-hash 完全一致；clinic.db 為 Phase 11 既有改動（0 ins/del、integrity ok），本次驗收未讀寫 |
| A6 | 排程（cron/scheduler/Prefect）未被修改 | **PASS** | `git diff --stat` 無任何排程檔；systemd timer/service mtime 停於 2026-11-06/11-13；crontab 僅 TWstock 任務 |
| A7 | pytest 與 py_compile 通過 | **PASS** | 4 passed in 1.45s；py_compile exit 0（三個檔案） |

**全部 A1–A7 通過。**

---

## 詳細證據

### A1 — 白名單審核拒絕（review_status != approved）✅
- pytest 輸出：`tests/test_daily_fetch.py::test_allowlist_rejects_non_approved PASSED [25%]`
- 程式：`src/scraper/policy.py:99-104` 在 `review_by_host[host] != "approved"` 時拋
  `PolicyError(reason="not_approved", message="主機名稱 ... 尚未核准抓取 (review_status=...)")`。
- 測試對 `"pending"` 與 `"rejected"` 兩種狀態皆斷言 `exc_info.value.reason == "not_approved"`，且 `approved` 通過（`check_url_allowed` 無异常）。
- 呼叫端 `run_daily_fetch`（`daily_fetch.py:86-91`）攔截 `PolicyError` 並寫入 `errors`，回傳明確錯誤。

### A2 — 每日配額上限 ✅
- pytest 輸出：`tests/test_daily_fetch.py::test_daily_fetch_cap_default PASSED [50%]`
- 常數：`src/visual/daily_fetch.py:16` `DAILY_FETCH_CAP = 30`；`daily_fetch.py:17` `BACKPRESSURE_THRESHOLD = 30`。
- `compute_daily_fetch_quota(pending_count=0, available_quota=50)` 回 `(30, "ok")`；`daily_fetch.py:45-47` 以 `min(cap, available_quota)` 確保不超過 cap。

### A3 — 背壓邊界（29 / 30 / 31）✅
- pytest 輸出：`tests/test_daily_fetch.py::test_backpressure_boundaries PASSED [75%]`
- 邊界邏輯：`daily_fetch.py:43` `if pending_count >= backpressure_threshold: return 0, "backpressure: ..."`。
- 測試斷言：待審 29 → quota 30（可抓）；待審 30 → quota 0 且 reason 含 "backpressure"；待審 31 → quota 0。`count_pending_candidates` 只數 `status == "candidate"` 的 JSON 檔（`daily_fetch.py:26-32`），`non_candidate` 檔（無 status）不計入。

### A4 — dry-run 零網路請求 ✅
- pytest 輸出：`tests/test_daily_fetch.py::test_dry_run_makes_zero_network_calls PASSED [100%]`
- 測試以 `MagicMock` 當 `fetch_fn`，斷言 `mock_fetch.call_count == 0`、`res["fetched"] == []`、`res["planned"]` 含該 URL。
- 程式：`daily_fetch.py:93` `if not dry_run and fetch_fn is not None:` — dry-run 永遠跳過 fetch，故 fetch_fn 呼叫次數為 0。

### A5 — 真值檔 SHA-256 unchanged；clinic.db 未改 ✅
真值檔 triple-hash，執行 pytest **前 / 後**逐項比對（完全一致）：

| 檔案 | SHA-256（前 / 後） |
|------|--------------------|
| `data/visual/golden/tree_blueprints_49.json` | `c793cc354fcb9ed6e8e94914fbfcfe6b553928c37b6a2706c6ac83df4d128402` ｜ 同前 |
| `data/visual/nhi400_manifest.json` | `5d43057d654c67bd7e9fd890214a17a712b6e707db4be04cbdd7e8705e647afa` ｜ 同前 |
| `data/visual/nhi200_v2_manifest.json` | `a3aaeb3a6a1e1061de7440c2a2e5bef25d607eef4203a8a16b950e5ec249d9ce` ｜ 同前 |

- 三個真值檔 pytest 前/後 hash 逐字相同 → Phase 64 驗證流程未觸動真值檔。
- **clinic.db**：於 `git status` 顯示 `M`，但 `git diff --stat` 為 `Bin 52199424 -> 52199424 bytes, 0 insertions(+), 0 deletions(-)`，`PRAGMA integrity_check` = `ok`、`page_index_trees` 92 列。此為 **Phase 11 既有改動**（依任務指示註明，非 Phase 64 產生）。本次 UAT 純唯讀：`tests/test_daily_fetch.py` 僅 `import` `src.scraper.policy` 與 `src.visual.daily_fetch`，全部使用 `tmp_path`（本機臨時檔）+ `MagicMock`，**從未 import 或寫入 clinic.db**，故本次驗收未對其產生任何變更。

### A6 — 排程設定未修改 ✅
- `git diff --stat`（tracked）僅四檔：`clinic.db`、`data/icd10/source_allowlist.json`、`scripts/swap_phase11_restaged.py`、`src/scraper/policy.py`。
- 全庫比對排程檔：`git diff --stat --all | grep -iE cron|sched|prefect|\.timer|\.service|\.sh` → **NONE**，無任何 cron/scheduler/Prefect/timer/service 檔被更動。
- systemd 檔案 mtime：`clinicbrain-nightly.timer` 停於 2026-11-06、`clinicbrain-nightly.service` 停於 2026-11-13（均早於本次 session，未觸及）。
- 使用者 crontab：僅 TWstock 相關任務（盤前報告等），無 clinicbrain 每日抓取排程。
- Prefect：僅作為 `.venv` 內建 library 出現，專案內無任何 scheduler/Prefect deployment 使用。
- 計畫 T4 / §2-(4) 明確「僅產出不啟用」，實測符合。

### A7 — pytest 與 py_compile 通過 ✅
- pytest：`============================== 4 passed in 1.45s ===============================`（exit 0）。
  完整列：`test_allowlist_rejects_non_approved` / `test_daily_fetch_cap_default` / `test_backpressure_boundaries` / `test_dry_run_makes_zero_network_calls`。
- py_compile（`.venv/bin/python3 -m py_compile src/scraper/policy.py src/visual/daily_fetch.py tests/test_daily_fetch.py`）：exit 0，無語法錯誤。

---

## 附加驗收：dry-run 預設值與零網路（任務步驟 3）✅

- `run_daily_fetch(..., dry_run: bool = True, ...)`：`daily_fetch.py:54`，**預設 `dry_run=True`**。
- CLI `main()`：`parser.add_argument("--dry-run", action="store_true", default=True, ...)`：`daily_fetch.py:110`，**CLI 預設亦為 dry-run**。
- dry-run 路徑不發網路請求之程式依據：
  - `daily_fetch.py:63` `count_pending_candidates` — 讀 `data/icd10/_nhi_edu_candidates/*.json`（本機 disk，無 socket）。
  - `daily_fetch.py:81` `load_allowlist` — 讀本機 JSON（無 socket）。
  - `daily_fetch.py:88` `check_url_allowed` — 僅 `urlsplit` + 字串/網域比對（`policy.py:64-110`，無 DNS/HTTP）。
  - `daily_fetch.py:93` fetch_fn 僅在 `not dry_run` 時才呼叫 → dry-run 下永不觸及任何真實抓取。
- 測試 `test_dry_run_makes_zero_network_calls` 以 `MagicMock` 驗證 `call_count == 0`，與上述路徑一致。

---

## 後續事項（不影響驗收）：D3 — health99 `/` path_prefixes 過寬

- `data/icd10/source_allowlist.json` 中 `health99.hpa.gov.tw` 之 `path_prefixes = ["/"]`，並附 `review_note = "待收窄：path_prefixes 過寬"`、`review_status = "approved"`、`reviewed_at = "2026-12-01"`。
- 此為「來源授權路徑過寬」的**內容審核後續事項**：health99 目前 `review_status=approved` 能過白名單關卡，但 `"/"` 前綴涵蓋該網域所有路徑（相較 medlineplus `/ency/`、nhs `/conditions/` 明顯寬鬆）。
- **不影響 A1–A7**：A1 的 `review_status` 核准關卡運作正常（三者皆 approved，正常放行；非 approved 則被拒）。path_prefixes 寬窄屬審核政策細化，非本 phase 驗收範圍，留待醫師/負責人後續審核收窄。

---

## 自我合规檢查（tester 自核）

| 禁止項目 | 狀態 |
|----------|------|
| 呼叫外部網站 | 未呼叫（pytest/tests 全程 tmp_path + mock；無 live fetch） |
| 改程式或資料 | 未改（僅 pytest / py_compile / sha256sum / git / sqlite 唯讀查詢） |
| commit / push | 未執行 |
| 改排程（cron/scheduler/Prefect） | 未執行，且確認未被改動 |

**結論：64-PLAN §4 A1–A7 全部 PASS，可結案。唯一保留項 D3（health99 `/` 路徑過寬）為審核細化後續事項，不影響驗收。**
