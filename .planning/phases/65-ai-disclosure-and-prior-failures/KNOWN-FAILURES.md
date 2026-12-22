# 已知失敗清單（Phase 65 決策：維持現狀）

- 決策日期：2026-12-02
- 決策內容：prod 雜湊守衛維持現行固定基準，不更新 `prod.sha256`、不改寫守衛。以下測試列為已知失敗，不視為本次改動造成的回歸。
- 依據：`65-SUMMARY.md` 類別 A。

## 已知失敗（9 項，prod 雜湊守衛）

| 測試節點 | 失敗型態 |
|---|---|
| `tests/test_phase12_acceptance.py::test_01_preflight_seed_topics` | FAILED |
| `tests/test_phase12_acceptance.py::test_02_e2e_generation_approval_and_consultation` | FAILED |
| `tests/test_phase12_acceptance.py::test_03_rejection_codes` | FAILED |
| `tests/test_phase12_acceptance.py::test_04_regeneration_lifecycle_debt03` | FAILED |
| `tests/test_phase12_acceptance.py::test_05_sync_export_gate` | FAILED |
| `tests/test_phase22_e2e_acceptance.py::test_db_sha256_unmodified` | FAILED |
| `tests/test_real_llm_batch.py::test_real_llm_faq_generation` | ERROR |
| `tests/test_real_llm_batch.py::test_real_llm_tree_rebuild` | ERROR |
| `tests/test_real_llm_batch.py::test_real_llm_log_privacy` | ERROR |

根因：`clinic.db` 由排程 pipeline 持續寫入，現有雜湊 `2267ae21...` 與基準 `5fb8328d...` 不符。

## 不在本清單內

其餘 57 項既有失敗（類別 B、C、D）同為 HEAD 既有問題，分類見 `65-SUMMARY.md`。本次決策只針對 prod 守衛。

## 重新評估時機

- 若決定更新基準或改為前後比對，移除本清單對應項目並重跑全量測試。
- 排程或正式庫的寫入策略改變時，需重新檢視。
