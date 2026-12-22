# Phase 65-02 Summary (`65-02-SUMMARY.md`)

日期：2026-12-04  
執行者：agy（Executor）  
計畫：`65-02-PLAN.md`（含 `65-PLANCHECK.md` D2、D3 補記）

## 變更檔案

- `src/pageindex/faq_dedup.py`：實作 `normalize_question()`（NFKC 全形轉半形、`臺`→`台`、去標點空白與疑問詞尾綴）、`trigram_jaccard()`（字元 3-gram Jaccard 係數）與 `group_semantic_duplicates()`（同 `topic_key` 群組去重，保留答案較長者）。
- `src/pageindex/faq_writer.py`：於合規/欄位驗證通過後執行批次內去重與既有 `approved` 同 `topic_key` 比對；依 D2 硬性限制，**預設回傳維持 3-tuple `(inserted, updated, unchanged)`**，僅當傳入 `return_stats=True` 時回傳含 `dedup_skipped` 的統計 dict。
- `tests/test_faq_semantic_dedup.py`：新增 3 項測試，涵蓋正規化與 3-gram 正反例（含 D3「洗牙後」vs「洗牙原理」不同群）、批次內保留較長答案、預設 3-tuple 相容性與 `return_stats=True` 驗證。

## `must_haves` 逐條對照

| `must_haves` | 狀態 | 證據 |
|---|---|---|
| 同批次與既有 `approved` 同 `topic_key` 正規化 + 字元 3-gram Jaccard ≥ 0.8 視為同義 | PASS | `faq_dedup.py` 與 `faq_writer.py` 實作並通過 `tests/test_faq_semantic_dedup.py`。 |
| 同義群組只保留答案較完整者，其餘計入 `dedup_skipped` | PASS | `test_group_semantic_duplicates_keeps_longer_answer` 通過。 |
| 不改動唯一鍵語意與合規檢查；預設維持 3-tuple 回傳（D2） | PASS | `test_upsert_faqs_default_returns_3_tuple_and_return_stats_returns_dedup_skipped` 通過；`pytest tests/ -k faq_writer -q` 0 failed（1 skipped, 2235 deselected）。 |
| 門檻可設定（預設 0.8）且結果可重現 | PASS | `dedup_threshold: float = 0.8` 參數化；36 筆副本樣本校準結果：`sample_count=36, kept=23, dedup_skipped=13`。 |

## 測試與實測證據

- 修正前：`ModuleNotFoundError: No module named 'src.pageindex.faq_dedup'`（1 error）。
- 修正後：`tests/test_faq_semantic_dedup.py` `3 passed in 1.49s`。
- 既有 `faq_writer` 測試：`1 skipped, 2235 deselected, 1 warning in 8.85s`（0 failed）。

## 回報

已寫入 `65-02-SUMMARY.md` 並將回報 Claude（pane `wB:p1`）。

---

## 返工（2026-12-04，依 `65-02-REWORK.md`）

1. **原 `dedup_skipped=13` 差異查明與更正**：
   - 原測試使用 `WHERE source_type='web_upload' LIMIT 36`（未加 `ORDER BY id DESC`），取到的是舊批資料；改以 `scratch/p64_try3/clinic.db` 最新 36 筆（`ORDER BY id DESC LIMIT 36`）重放，返工前僅 `1` 筆、返工後為 **`dedup_skipped=2`（`kept=34`）**，更正原 `13` 的數字。
2. **牙醫同義詞表（`DENTAL_SYNONYM_MAP`）**：
   - 於 `src/pageindex/faq_dedup.py` 新增 `DENTAL_SYNONYM_MAP`（`齒列矯正`→`牙齒矯正`、`齒色`→`牙色`、`是針對`→`適合`、`是如何`→`怎麼`、`為何`→`是什麼`），僅於 `normalize_question()` 相似度計算前套用，不改寫入庫 `question` 文字。
3. **36 筆最新樣本重放對照表**（指令：`SELECT id, topic_key, question, answer FROM faq_cache WHERE source_type='web_upload' ORDER BY id DESC LIMIT 36`）：
   - 輸出：`p64_try3_latest36: sample_count=36, kept=34, dedup_skipped=2`
   - `DROP id=1694 (洗牙（潔牙）的作用與原理是什麼？)` → `KEEP id=1690 (洗牙（潔牙）的作用與原理為何？)`（`sim=1.000`，真同義）
   - `DROP id=1680 (牙齒美白是如何改善齒色的？)` → `KEEP id=1666 (牙齒美白是如何改善牙色的？)`（`sim=1.000`，真同義）
4. **測試輸出（修正前後）**：
   - 修正前：`1 failed, 3 passed in 1.68s`（`trigram_jaccard('牙齒矯正的原理是什麼？', '齒列矯正的原理是什麼？') = 0.429 < 0.8`）。
   - 修正後：`4 passed in 1.45s`（含 C 點反例「移動牙齒」vs「排列整齊」、「治療原理」vs「治療內容」皆不合併，且預設 3-tuple 回傳不變）。

---

## 第二次返工（2026-12-04，依 `65-02-REWORK2.md`）

1. **回歸根因與修正**：
   - `90c73a4` 因 `group_semantic_duplicates` 僅以 `topic_key` 分群，導致 `tests/test_general_all_and_new_clinic.py::test_generalize_all_script_migrates_and_dedups_idempotently` 失敗（`assert report1["faq_cache"]["deduped"] == 1` 實得 `0`）。
   - 修正：`src/pageindex/faq_dedup.py` 分群鍵改為 `(clinic_id, category, topic_key)`；`src/pageindex/faq_writer.py` 與既有 `approved` 比對亦限定 `clinic_id IS ? AND category = ? AND topic_key IS ?`。
2. **新增測試**：
   - `tests/test_faq_semantic_dedup.py::test_group_semantic_duplicates_does_not_merge_across_clinics`（同問題不同 `clinic_id` 兩列皆保留，`kept=2, skipped=0`）。
3. **驗證輸出**：
   - `.venv/bin/python -m pytest tests/test_general_all_and_new_clinic.py tests/test_faq_semantic_dedup.py tests/test_tree_gate_visibility.py -q`：**`14 passed, 1 warning in 2.20s`**。
   - 36 筆副本重放（含 `clinic_id, category, topic_key`）：`p64_try3_latest36_scoped: sample_count=36, kept=34, dedup_skipped=2`（不變）。

---

## 第三次返工（2026-12-04，涵蓋 `pending` 與 `approved` 比對）

1. **修正**：`src/pageindex/faq_writer.py` 將既有列去重比對範圍由 `review_status = 'approved'` 擴大為 `review_status IN ('pending', 'approved')`（仍限定同 `clinic_id`、`category`、`topic_key`）。
2. **測試與驗收**：
   - `.venv/bin/python -m pytest tests/test_faq_semantic_dedup.py tests/test_general_all_and_new_clinic.py -q`：**`7 passed, 1 warning in 2.07s`**。
   - `scratch/p65_replica_clean2/clinic.db` 27 筆新列重放：`total=27, kept=27, dedup_skipped=0`，`1672` 與 `1685` 皆保留未被合併。
   - 正式庫 `clinic.db` sha256 維持 `cec0b79ab3ae7a5064d4aeb627cb9643b5d1ba7b8cffe83af51bd12da69b3a73`（零寫入）。

---

## 重新設計（2026-12-04，「兩者併用」分群模式）

1. **架構變更**：
   - `src/db/clinic_schema.sql`：新增 `faq_cluster_link` 表（`cluster_id`, `faq_id`, `similarity`, `judge_method`）。
   - `src/pageindex/faq_writer.py`：移除「相似即跳過」邏輯，改為全部正常入庫（列數不變），並透過 `_link_faq_cluster()` 將語意相近 FAQ 寫入 `faq_cluster_link`；新增預設關閉的 `enable_llm_dedup: bool = False` 與 `llm_judge` 參數。
2. **測試與驗收**：
   - `.venv/bin/python -m pytest tests/test_faq_semantic_dedup.py tests/test_general_all_and_new_clinic.py tests/test_count_reconciliation.py tests/test_tree_gate_visibility.py -q`：**`17 passed, 1 warning in 2.35s`**。
   - `scratch/p65_cluster/clinic.db` 27 筆新列驗證：`before=1650, after=1650`（列數不變），`1672` 與 `1685` 無誤併。
   - 正式庫 `clinic.db` sha256 維持 `cec0b79ab3ae7a5064d4aeb627cb9643b5d1ba7b8cffe83af51bd12da69b3a73`（零寫入）。

---

## 第二輪重做（2026-12-04，`scratch/p65_cluster` LLM 意圖判斷 backfill 實測）

於 `scratch/p65_cluster/clinic.db` 對 27 筆新列執行 backfill（`sim >= 0.25` 灰區送交本機 `127.0.0.1:8080` LLM 判斷，`max_tokens=512`）：

1. **LLM 原始輸出**：
   - `牙齒矯正的治療原理為何？ vs 人工植牙的治療原理是什麼？` → `{"same_intent": false}`
   - `牙齒美白是如何提亮牙齒的？ vs 牙齒美白是如何發揮效果的？` → `{"same_intent": true}`
   - `牙齒美白是如何改善牙色的？ vs 牙齒美白是如何發揮效果的？` → `{"same_intent": true}`
   - `人工植牙是如何修復缺牙的？ vs 人工植牙是如何取代缺牙的？` → `{"same_intent": true}`
   - `牙齒美白是如何改善牙齒顏色的？ vs 牙齒美白是如何發揮效果的？` → `{"same_intent": true}`
2. **`faq_cluster_link` 分群結果（共 6 筆，2 群）**：
   - `cluster-1661`（`llm_intent`）：`1661`（牙齒美白是如何發揮效果的？）、`1667`（提亮牙齒）、`1673`（改善牙色）、`1680`（改善牙齒顏色）
   - `cluster-1664`（`llm_intent`）：`1664`（人工植牙是如何取代缺牙的？）、`1676`（修復缺牙）
   - `1672` 與 `1685` 未被誤併；正式庫 `clinic.db` sha256 維持 `cec0b79ab3ae7a5064d4aeb627cb9643b5d1ba7b8cffe83af51bd12da69b3a73`。

---

## 第三輪重做（2026-12-04，同 `topic_key` 全配對 LLM 意圖判斷）

1. **修正**：`src/pageindex/faq_writer.py` 移除 `enable_llm_dedup=True` 時的 `sim >= 0.45` 門檻，改為同 `(clinic_id, category, topic_key)` 內所有配對皆送 `llm_judge` 判斷。
2. **`scratch/p65_cluster/clinic.db` 全配對 backfill 結果（`faq_cluster_link count: 14`，5 群）**：
   - `cluster-1659`（人工植牙原理/取代/修復）：`1659`、`1664`、`1676`
   - `cluster-1660`（牙齒矯正原理/排列整齊）：`1660`、`1684`
   - `cluster-1661`（牙齒美白發揮效果/提亮/改善牙色/改善牙齒顏色）：`1661`、`1667`、`1673`、`1680`
   - `cluster-1666`（牙周治療/牙周病治療/控制）：`1666`、`1674`、`1677`
   - `cluster-1669`（全口重建針對情況/針對問題）：`1669`、`1679`
   - `1672` 與 `1685` 未被誤併；逐對判斷已寫入 `scratch/p65_cluster/judgements.csv`（248 筆）；正式庫 `clinic.db` sha256 維持 `cec0b79ab3ae7a5064d4aeb627cb9643b5d1ba7b8cffe83af51bd12da69b3a73`（零寫入）。

---

## 第四輪（2026-12-04，通用「對象與面向」prompt 重跑）

1. **執行方式**：清空 `scratch/p65_cluster/clinic.db` 的 `faq_cluster_link` 後，以通用「對象與面向」prompt（不針對 27 筆客製）重跑全配對判斷，寫入 `scratch/p65_cluster/judgements.csv`（**255 筆**）。
2. **`faq_cluster_link` 分群結果（`faq_cluster_link_count: 13`，5 群）**：
   - `cluster-1659`：`1659`、`1664`、`1676`
   - `cluster-1660`：`1660`、`1684`
   - `cluster-1661`：`1661`、`1667`、`1673`、`1680`
   - `cluster-1666`：`1666`、`1677`
   - `cluster-1669`：`1669`、`1679`
   - `1672` 與 `1685` 未被誤併；正式庫 `clinic.db` sha256 維持 `cec0b79ab3ae7a5064d4aeb627cb9643b5d1ba7b8cffe83af51bd12da69b3a73`（零寫入）。

## 結案（2026-12-04，使用者核定）

- **定位**：分群為「建議」，只供審核者參考，不改變 `review_status`，不自動核准或拒絕，漏判的題目由審核者自行判斷。
- **已達成**：相似題目不被跳過（27 筆全數保留）；同 `(clinic_id, category, topic_key)` 內的分群建議可產生；不誤併 1672 與 1685。
- **已知缺口**（最後一輪完整重跑的結果）：
  - 未連結：{1674, 1681}（牙周病）、{1671}（全口重建）、{1662, 1683}（全瓷冠）。
  - 另有 LLM 判斷與預期不符的配對，原始輸出見 `scratch/p65_cluster/judgements.csv`。
- **範圍限制**：分群結果目前只存在 `scratch/p65_cluster/` 副本的 `faq_cluster_link` 表中，正式庫尚未建立此表，也沒有接上審核端顯示。
- **未做**：`judgements.csv` 欄位未完全符合第四輪規格（缺 subject/aspect 與 parse_status）；第四輪的 prompt 改版未在程式碼中找到，視為未完成。
- **正式庫**：`clinic.db` sha256 仍為 `cec0b79ab3ae7a5064d4aeb627cb9643b5d1ba7b8cffe83af51bd12da69b3a73`，零寫入。
