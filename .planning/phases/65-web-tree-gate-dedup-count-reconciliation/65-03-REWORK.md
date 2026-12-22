# 65-03 返工要求（Claude 核實後退回）

核實發現：
1. `reconcile_faq_counts()` 已定義，但 `run_batch` 從未呼叫。計畫 must_haves 要求「不一致時寫 count_mismatch 日誌並以非零碼結束」，目前沒有這個保護。
2. SUMMARY 宣稱「37 vs 36 已由 page_faq_delta 口徑一致」，但這是推測，沒有實測。try3 上找不到跨頁重複列，差額來源仍未解釋。

返工範圍（只限 Plan 03）：
A. 在 `run_batch` 結束處呼叫 `reconcile_faq_counts(initial, final, page_deltas)`；不一致時 log `count_mismatch` 含 initial/final/sum/各頁差，並使 `main()` 回傳非零碼（dry-run 亦同）。測試需覆蓋不一致會回非零。
B. 實證：在全新副本上完整跑一次（同一批候選、每日切片 25、時間預算 1200 秒，只寫 `scratch/p65_replica_run/clinic.db`，由正式庫 backup 複製，不得直接寫正式庫）。產出一張對照表，逐頁列出：
   - 日誌中該頁 `faq_inserted`（upsert 回傳的 inserted）
   - 該頁 `page_faq_delta`（列數前後差）
   - 該頁 faq_provenance 中 `first_source_url == 該頁` 的列數
   - 該頁 `touch_count>1` 的列數（被 UPDATE 的次數）
   並給出總數：sum(inserted)、sum(page_faq_delta)、最終列數差、provenance 列數。
C. 若 sum(inserted) ≠ 列數差，逐列找出差額的確切 faq_id 與來源頁，寫入 SUMMARY。不得以調整測試或門檻讓對帳通過。
D. 37 vs 36 的解釋必須以 B 的實測結果支持；若新副本無法重現差額，明確寫「無法重現」，不得推測。
E. 基準比對：沿用 370c29b 前的基準方法（worktree + 複製 clinic.db + --continue-on-collection-errors），新增失敗必須為零。
F. 正式 clinic.db 禁止寫入；不得修改 prefect.yaml；只 git add 本計畫檔案，不碰既有未提交變更。
G. Commit：fix(batch): enforce faq count reconciliation and verify on fresh replica，結尾 Co-Authored-By: Claude Haiku 5.5 <noreply@anthropic.com>。
H. 更新 65-03-SUMMARY.md（新增「返工」節，更正原先「已一致」的宣稱），回報 wB:p1。
