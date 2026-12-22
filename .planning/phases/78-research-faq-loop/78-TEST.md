# Phase 78 測試報告（78-TEST）

- **執行者**：Claude（代 Hermes 執行；Hermes 因模型服務 404 未能完成，見下方）
- **執行時間**：2026-12-22 15:22:34 CST
- **工作目錄**：`/home/hsuyungfeng/DevSoft/clinicbrain-p78`
- **基準 Commit**：`403c248`（`feat/p78-research-faq-loop`）
- **資料庫**：未寫入；測試使用暫存 DB 與既有測試設定

## 執行指令

```bash
.venv/bin/python -m pytest -q tests/test_research_faq_draft.py tests/test_research_faq_import.py tests/test_faq_read_guard.py tests/test_research_*.py
```

## 結果

```
61 passed in 2.00s
```

- 通過：61　失敗：0

## Hermes 未能執行的原因

- Hermes 兩次派工（2:50 PM、3:16 PM）都在第一步回傳 `404 Publisher model projects/z-ai/glm-4.7 was not found`，未執行任何測試。
- 預設模型已確認為 Qwen4-35B-A3B；glm-4.7 來源未找到，待另行處理。

## 既有失敗（非本次引入）

- `tests/test_faq_*.py` 合併執行時有 14 項失敗，在 `origin/main` 上同樣失敗，已追蹤於 issue #6。本指令組未納入這些測試。

## 回報

- 狀態：已完成（Claude 代跑）
- 備註：正式 Hermes 報告待其模型設定修復後再補。
