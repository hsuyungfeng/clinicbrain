# Phase 78 預檢報告（78-PRECHECK）

- **預檢日期**：2026-12-22
- **工作目錄**：`/home/hsuyungfeng/DevSoft/clinicbrain-p78`
- **分支 / Commit**：`feat/p78-research-faq-loop` @ `fca4953`（`Merge pull request #4 from hsuyungfeng/feat/p77-research-evidence-pack`）
- **Git 狀態**：僅有未追蹤目錄 `?? .planning/phases/78-research-faq-loop/`

## 1. 環境檢查

| 項目 | 狀態 | 說明 |
|---|---|---|
| worktree `.venv/bin/python` | 不存在 | 須改用主目錄 `/home/hsuyungfeng/DevSoft/clinicbrain/.venv/bin/python`（Python 3.12） |
| worktree `clinic.db` | 不存在 | 主目錄 `/home/hsuyungfeng/DevSoft/clinicbrain/clinic.db` 存在（54,566,912 bytes，2026-12-22 14:03） |
| `data/research/` | 存在 | 含 `allowlist.json`、`phase1_topics.example.json` |

## 2. API 指向 DB 複本方式

依 `src/api/config.py`：

```python
db_path: Path = Path(os.getenv("CLINICBRAIN_DB_PATH", str(PROJECT_ROOT / "clinic.db")))
```

啟動測試 API 指向 DB 複本的標準指令（不寫正式庫、不衝突既有 Port）：

```bash
CLINICBRAIN_DB_PATH=/path/to/clinic_copy.db \
  /home/hsuyungfeng/DevSoft/clinicbrain/.venv/bin/python \
  scripts/run_api_server.py --host 127.0.0.1 --port 8003 --allow-no-auth
```

## 3. Port 對照（`notes/local-ports.md`）

| Port | 登記服務 | 備註 |
|---|---|---|
| `3000` | Hermes WhatsApp Bridge | |
| `3002` | Firecrawl API | 127.0.0.1 |
| `4200` | Prefect 3 Server UI/API | |
| `5001` | `DrtoolboxLocalServer` | |
| `8000` | `TWstock` | 注意：`src/api/config.py` 預設值仍為 8000，**勿直接沿用** |
| `8001` | `TWstock` | |
| `8002` | `clinicbrain` 正式 API | `~/.config/systemd/user/clinicbrain-api.service` |
| `8052` | `streamlit` | |
| `8080` | Local LLM (`llama.cpp`) | |
| `15432` | Prefect PostgreSQL | |

- 測試服務建議埠：`8003`（未登記，啟動前請以 `../scripts/check-ports.sh 8003` 確認）。

## 4. 測試基準（Baseline）

使用 `/home/hsuyungfeng/DevSoft/clinicbrain/.venv/bin/python` 執行：

- `pytest -q tests/test_research_*.py --tb=short`：**51 passed in 1.48s**
- `pytest -q tests/test_research_*.py tests/test_faq_*.py --tb=short`：於 collection 階段中斷，原因為 `tests/test_faq_review_migration.py` 嘗試讀取 `/home/hsuyungfeng/DevSoft/clinicbrain-p78/clinic.db`（`FileNotFoundError`）。待執行階段於 worktree 備妥 `clinic.db` 複本（或還原 `db/clinic_dump.sql`）後即可取得完整基準。

## 回報

- 狀態：已完成
- 產出檔：`clinicbrain-p78/.planning/phases/78-research-faq-loop/78-PRECHECK.md`
- 備註：未寫入正式 `clinic.db`、未重啟服務、未執行 `git push`；本產出檔為唯一正式回報管道。
