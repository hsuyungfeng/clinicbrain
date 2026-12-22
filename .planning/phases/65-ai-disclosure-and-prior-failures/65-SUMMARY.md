# Phase 65 SUMMARY：既有測試失敗唯讀分類與全量回歸比對

- 執行者：agy（executor）
- 日期：2026-12-02
- 性質：唯讀分類與比對（未修改任何程式、測試、`clinic.db`、`prod.sha256`、`golden/`、`blind/`）

---

## 1. 全量回歸比對結果（W2）

| 指標 | HEAD 基準（`.scratch/baseline_full.txt`） | 目前工作區（`.scratch/mine_full3.txt`） |
|---|---|---|
| 總計 | 65 failed, 2118 passed, 4 skipped, 3 errors | 63 failed, 2129 passed, 4 skipped, 3 errors |
| 失敗/錯誤節點數 | **68** | **66** |
| `only_in_mine3`（新增失敗） | — | **0（空集合）** |
| `only_in_baseline`（工作區已通過） | `tests/test_query_disclaimer_field.py`（2 項） | 已通過 |

**結論**：Phase 65（AI 揭露）改動未新增任何測試失敗（`only_in_mine3` 為空）。

---

## 2. HEAD 基準 68 項失敗/錯誤分類（W3）

### 類別 A：prod 雜湊守衛（9 項）

`clinic.db` 現有 SHA-256 為 `2267ae21beaf796fed85363db39fb6880d5cb72bec910b9b12d8678be2432579`，與測試鎖定的歷史基準不符。

| 測試節點 | 錯誤訊息關鍵行（`.scratch/baseline_full.txt`） | `mine_full3` 狀態 |
|---|---|---|
| `tests/test_phase12_acceptance.py::test_01_preflight_seed_topics` | `AssertionError: 正式 clinic.db 雜湊改變！基準: 5fb8328d..., 現有: 2267ae21...` | 仍失敗 |
| `tests/test_phase12_acceptance.py::test_02_e2e_generation_approval_and_consultation` | 同上 | 仍失敗 |
| `tests/test_phase12_acceptance.py::test_03_rejection_codes` | 同上 | 仍失敗 |
| `tests/test_phase12_acceptance.py::test_04_regeneration_lifecycle_debt03` | 同上 | 仍失敗 |
| `tests/test_phase12_acceptance.py::test_05_sync_export_gate` | 同上 | 仍失敗 |
| `tests/test_phase22_e2e_acceptance.py::test_db_sha256_unmodified` | `AssertionError: 正式資料庫 SHA-256 遭改動！預期：0089ca28... 實際：2267ae21...` | 仍失敗 |
| `tests/test_real_llm_batch.py::test_real_llm_faq_generation`（ERROR） | `AssertionError: 正式 clinic.db 於測試開始前雜湊不吻合！assert '2267ae21...' == '5fb8328d...'` | 仍 ERROR |
| `tests/test_real_llm_batch.py::test_real_llm_tree_rebuild`（ERROR） | 同上 | 仍 ERROR |
| `tests/test_real_llm_batch.py::test_real_llm_log_privacy`（ERROR） | 同上 | 仍 ERROR |

---

### 類別 B：資料期望過時（38 項，其中 2 項於 `mine_full3` 已通過）

因 `clinic.db` 後續演進（如 `generalize_all_knowledge.py` 將診所專屬 FAQ/Tree `clinic_id` 設為 `NULL`、新增 `faq_cache` / `review_status` 資料、批次重建跳過邏輯變更），導致寫死舊資料筆數、`clinic_id` 或排序的測試失敗。

| 測試檔案 / 節點 | 數量 | 錯誤訊息關鍵行（`.scratch/baseline_full.txt`） | `mine_full3` 狀態 |
|---|---|---|---|
| `tests/test_api_cache_first.py`（2 項） | 2 | `assert 200 == 400`（缺失 `clinic_id` 時已不再回傳 400） | 仍失敗 |
| `tests/test_api_server_cli.py::test_phase05_full_e2e_workflow` | 1 | `assert 0 >= 6` | 仍失敗 |
| `tests/test_api_sync.py::test_sync_export_all_entities` | 1 | `assert 0 >= 6` / `AssertionError: None != '3503190424'` | 仍失敗 |
| `tests/test_batch_distill_clinic_trees.py`（3 項） | 3 | `clinic_id` 為 `None`、筆數不符預期 | 仍失敗 |
| `tests/test_batch_runner.py`（2 項） | 2 | `AssertionError: assert 0 == 1` | 仍失敗 |
| `tests/test_batch_tree_rebuild.py`（6 項） | 6 | `assert 'skipped' == 'rebuilt'/'rejected'/'unchanged'/'error'` | 仍失敗 |
| `tests/test_cache_first_router.py`（2 項） | 2 | `missing_clinic_id` 未拋錯、`assert 0 >= 20` | 仍失敗 |
| `tests/test_clinic_first_router.py::test_r9_design_g_real_db_40_faqs_retrieval` | 1 | `AssertionError: 正式庫複本診所 FAQ 筆數預期 40，實得 0` | 仍失敗 |
| `tests/test_faq_conflicts.py::test_find_similar_clinic_faqs_retrieval` | 1 | `assert 0 >= 1` | 仍失敗 |
| `tests/test_faq_review_migration.py`（2 項） | 2 | `assert 145 == 0`、`assert "'approved'" == "'pending'"` | 仍失敗 |
| `tests/test_general_expansion_e2e.py::test_general_expansion_e2e_lifecycle` | 1 | `assert 0 >= 1` | 仍失敗 |
| `tests/test_mark_tree_regen.py::test_set_needs_regeneration_modifies_only_target_column` | 1 | `assert False` | 仍失敗 |
| `tests/test_multi_clinic.py`（2 項） | 2 | `clinic_id` 過濾結果與舊資料期望不符 | 仍失敗 |
| `tests/test_patient_clinic_scope.py::test_t2_1_unset_clinic_id_matches_28_03` | 1 | 資料筆數/範圍與舊期望不符 | 仍失敗 |
| `tests/test_patient_consult.py::test_irrelevant_evidence_filtered_to_general_draft` | 1 | 證據過濾結果與舊期望不符 | 仍失敗 |
| `tests/test_phase22_e2e_acceptance.py::test_paronychia_retrieval_contains_home_care` | 1 | `assert 13 == 8` | 仍失敗 |
| `tests/test_query_disclaimer_field.py`（2 項） | 2 | `assert 'general' == 'clinic'` | **已通過** |
| `tests/test_review_faq_cli.py`（2 項） | 2 | `assert '目前沒有' in ...（共 50 筆）`、ID 1657 內容變動 | 仍失敗 |
| `tests/test_review_gate_retrieval.py`（2 項） | 2 | `assert False`、關鍵字「甲溝炎」檢索結果排序差異 | 仍失敗 |
| `tests/test_router.py::test_handle_query_special_missing_clinic_id_raises_value_error` | 1 | 未拋出 `ValueError` | 仍失敗 |
| `tests/test_vendome_distillation.py`（3 項） | 3 | `AssertionError: 0 != 54`、`0 != 27`（凡登 `clinic_id` 歸零） | 仍失敗 |

---

### 類別 C：環境缺件 / Playwright Asyncio 衝突（10 項）

| 測試檔案 / 節點 | 數量 | 錯誤訊息關鍵行（`.scratch/baseline_full.txt`） | `mine_full3` 狀態 |
|---|---|---|---|
| `tests/test_ocr_draft.py::test_real_tesseract_english` | 1 | `ModuleNotFoundError`（缺少 tesseract / pytesseract 環境） | 仍失敗 |
| `tests/test_edu_web_endpoints.py::test_edu_page_playwright_renders_7_sections_and_svg` | 1 | `playwright._impl._errors.Error: It looks like you are using Playwright Sync API inside the asyncio loop.` | 仍失敗 |
| `tests/test_nhi400_browser_render.py::test_nhi400_specialty_blueprints_render` | 1 | 同上（Playwright Sync API / asyncio loop 衝突） | 仍失敗 |
| `tests/test_playwright_scraper.py`（3 項） | 3 | 同上（Playwright Sync API / asyncio loop 衝突） | 仍失敗 |
| `tests/test_visual_assets_deep_audit.py::test_key_corrected_topics_drawer_routing_and_browser_render` | 1 | 同上（Playwright Sync API / asyncio loop 衝突） | 仍失敗 |
| `tests/test_visual_assets_real_ir.py`（2 項） | 2 | 同上（Playwright Sync API / asyncio loop 衝突） | 仍失敗 |
| `tests/test_visual_video_queue.py::test_render_e2e_fast_landscape_and_portrait` | 1 | 同上（Playwright Sync API / asyncio loop 衝突） | 仍失敗 |

---

### 類別 D：其他（程式 / 前端 / Schema / 守衛規則差異）（11 項）

| 測試檔案 / 節點 | 數量 | 錯誤訊息關鍵行（`.scratch/baseline_full.txt`） | `mine_full3` 狀態 |
|---|---|---|---|
| `tests/test_consult_engine_browser.py::test_consult_missing_engine_script_falls_back_to_static` | 1 | `AssertionError: assert 1 == 0` | 仍失敗 |
| `tests/test_consult_visual_ui.py`（2 項） | 2 | 腳本順序與 `?v=20261106-2` 版本參數差異 | 仍失敗 |
| `tests/test_patient_consult_ui.py::test_consult_has_no_inline_script_and_loads_external_js` | 1 | HTML 含 `?v=...` 版本參數導致字串比對失敗 | 仍失敗 |
| `tests/test_visual_review_ui.py::test_ask_page_renders_cited_visual_player` | 1 | `Page.evaluate: ReferenceError: v is not defined at buildAskVisualPlayer` | 仍失敗 |
| `tests/test_faq_read_guard.py::test_no_unauthorized_faq_cache_reads` | 1 | `src/refresh/detector.py:123 -> "FROM faq_cache WHERE review_status = 'approved'"` 觸發直接讀取守衛 | 仍失敗 |
| `tests/test_medical_safety.py::test_backscan_clinic_upload_faqs` | 1 | `AssertionError: FAQ id=971 被誤判為劑量處方 (規則: DX-4)` | 仍失敗 |
| `tests/test_nightly_systemd_templates.py::test_nightly_service_template` | 1 | systemd 範本內容與測試期望不符 | 仍失敗 |
| `tests/test_phase20_hardening.py::test_status_endpoint_has_no_db_dependency` | 1 | `AssertionError: 找不到狀態端點 assert []` | 仍失敗 |
| `tests/test_rag_bm25_retrieval.py::test_all_search_entities_compatibility` | 1 | `sqlite3.OperationalError: no such column: title` | 仍失敗 |
| `tests/test_scraper_runner.py::test_runner_unallowlisted_url` | 1 | `assert 1 == 2` | 仍失敗 |

---

## 3. 回報

- 已寫入 `65-SUMMARY.md`，並回報 planner（pane `wB:p1`）。
