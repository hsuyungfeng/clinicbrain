# Phase 71 PLANCHECK（agy，2026-12-15）

**結論：PASS**（阻斷項 0 項；討論項 3 項，執行前需使用者確認）

## 核對項目（唯讀）
1. **程式碼位置與旗標傳遞**：
   - `nightly_batch_flow`（`src/batch/prefect_flows.py:248`）、`nightly_batch_task`（`:109`）、`prefect.yaml:48` 與 `scripts/run_nightly_batch.py:130` 位置皆正確 ✔。
2. **審核閘門**：
   - `autodraft_tree_to_pending`（`src/visual/autodraft.py:1366`）確實恆寫入 `pending` 且不覆寫既有資產（`already_exists`）✔。
   - `medical_safety` 在 `src/visual/autodraft.py` 未直接出現（見 D1）。
3. **時間預算與 LLM 鎖**：
   - `time_budget_seconds` 預設 `3600.0`（`prefect.yaml:48`），計畫以 `max_visual_autodraft=3` 控制負載 ✔。
4. **測試可隔離性**：
   - 任務 5 明定在隔離 DB 執行，不得碰正式 `clinic.db` ✔。

## 阻斷項
- 0 項。

## 討論項（非阻斷）
- **D1（`medical_safety` 確認）**：`src/visual/autodraft.py` 內未直接出現 `medical_safety`，執行任務 3 時須確認 `_generate_candidate` 是否已內含安全檢查，若無須補上並加測試。
- **D2（任務 4 與決策 b 口徑衝突）**：任務 4 寫「同一晚的影片階段需能渲染新動畫」，但決策 b 建議「渲染前先核准」。若採「先核准後渲染」，當晚 `pending` 草稿不會被 `video_render` 渲染；執行前須依使用者對決策 b 的裁示對齊。
- **D3（上限 N 與 `prefect deploy`）**：`max_visual_autodraft`（建議 3）與執行 `prefect deploy --name clinicbrain-nightly-batch` 皆須取得使用者明確同意。
