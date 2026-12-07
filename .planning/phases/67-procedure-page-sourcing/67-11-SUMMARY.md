# Phase 67-11 執行摘要 (`67-11-SUMMARY.md`)

- **日期**：2026-12-07
- **執行角色**：Executor
- **狀態**：**已完成**

---

## 1. 變更內容

1. **`clinicbrain/src/scraper/distill_pipeline.py`**
   - 將 `_default_llm(prompt: str) -> str` 改為 `def _default_llm(prompt: str, *, sampling: Optional[dict] = None) -> str`，並將 `sampling=sampling` 轉傳給 `local_llm_call(prompt, timeout=420, sampling=sampling)`。
   - 未修改 `OFFICIAL_MAX_TOKENS`（維持 4096）、`MAX_SOURCE_CHARS`、閘門、67-08 對齊判準、禁用詞、`_accept_faq` 其餘步驟或排程。

2. **`clinicbrain/tests/test_official_edu.py`**
   - 新增 `test_default_llm_forwards_sampling_for_official_web`：以 mock 驗證 `official_web` 路徑的 `sampling`（含 `max_tokens=4096` 與 `chat_template_kwargs.enable_thinking=False`）確實抵達 `local_llm_call`，且單參數 `_default_llm("x")` 維持 `sampling=None`。
   - 新增 `test_general_and_clinic_paths_call_llm_with_single_arg`：驗證 `general` 與 `clinic` 路徑仍以單參數呼叫 `llm`。

---

## 2. 驗證結果

- **單元測試**：`.venv/bin/python -m pytest tests/test_official_edu.py tests/test_tree_gate_visibility.py -q` → **21 passed in 2.19s**（高於 67-10 的 19 passed）。
- **`git diff` 檢查**：`src/scraper/distill_pipeline.py` 僅 `_default_llm` 簽章與呼叫行變更，其餘常數、閘門與判準未動。
- **5 次唯讀實跑**：見 `67-11-VALIDATION.md`，5 / 5 次 `finish_reason=stop`、`reasoning_len=0`、`content_len=613–774`、可被 `_parse_faq_items` 解析，驗收 **PASS**。
- **正式庫 `clinic.db` SHA-256**：`4473539f56cd3ab99c90a98b593306903f4b0a1735a3da5e357766952a96721f`（前後一致，零寫入）。
