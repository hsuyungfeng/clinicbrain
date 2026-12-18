# clinicbrain 里程碑規劃

（2026-12-17 從 `AGENTS.md` §6 搬出：這是規劃進度，不是給代理的行為指令。）

## 里程碑

* **Phase 39（已交付）：健保 200 大疾病動畫批次編譯、全景審核矩陣與資產去重**
  - 完成雙模型編譯流程（DeepSeek 提煉部位特徵 + 本地 8080 編譯 24 秒 IR）。
  - 新增牙科 (`dental_oral`)、中醫 (`tcm_meridian`) 等專科圖元藍圖。
  - 後台實裝「臨床知識庫資產審核全景矩陣」與「🎬 醫學動畫管理」快捷膠囊。
  - 實施全庫視覺資產去重，剔除 161 筆歷史舊版，收斂為 198 筆唯一權威 24 秒醫學動畫。
* **Phase 40（已交付）：臺灣健保 201-400 大次級盛行疾病動畫管線與全景索引擴充 (NHI 201-400 Scale & Index Expansion)**
  - 建立 1-400 大基層疾病資料庫全景索引（`nhi_catalog_1_400` + `nhi_catalog_fts`），提供 LLM 在診所諮詢時精準引用。
  - 擴充第 201 至 400 項次專科解剖圖元（眼科黃斑部、耳鼻喉哮吼聲帶、泌尿精索、牙周 GTR、中醫特種針法）。
  - DeepSeek 與本機雙模自癒生成 200 筆 24 秒動畫草稿，完成 Playwright 抽幀審計與 200 筆 pending 入庫（全庫收斂為 400 筆資產）。
* **Phase 41：動態規格標準化與 3D 臨床解剖探索 (Motion-Prompt Integration & BodyVista 3D Anatomy PoC)**
  - 將 `motion-prompt` 動態規格與緩動預設抽取為輕量模組整合至 `clinic-visual-batch`。
  - 本機 clone `FreedomIntelligence/BodyVista` 執行沙盒 PoC，評估 3D 解剖模型檔案體積與醫美專科精細度。
  - 若 PoC 通過，規劃 3D 解剖檢視器前端組件與 PageIndex `doc_id` 自動連動架構。
* **Phase 44：次世代生動向量視覺引擎全面升級 (Next-Gen Dynamic Vector Visual Engine)（優先執行中）**
  - 在 `visual_engine.js` 封裝 `ClinicMotion` 物理數學庫（非線性緩動、果凍回彈、呼吸微律動）。
  - 全量升級 11 大專科藍圖（2.5D 半透明體積漸層、高光掃過、深層環境陰影與同心圓漣漪）。
  - 對照場景顫動與修復時間軸金色粒子綻放演繹。
  - Playwright 確定性渲染驗證，零資料庫遷移，使全庫 398 部動畫立竿見影煥然一新。
* **Phase 43：自動化動態解說動畫影片佇列 (Automated Explainer Video Queue)（Phase 44 完成後接續）**
  - 整合 `demo/visual/render_video.py` 與夜間批次排程，將已升級次世代光影之 24 秒動畫自動渲染為 1080p H.264 MP4（16:9 橫屏與 9:16 豎屏雙規格）。
  - 供診所電視看板、衛教平板離線循環播放與社群媒體短影音推播。
* **Phase 42：病人端多診所聯合諮詢與即時引導 (Multi-Clinic Patient Federated Consultation)**
  - 在病人諮詢端點支援自適應推薦診所與院所特約醫師門診時段。
  - 動態關聯已昇華之基層 ICD-10 解說動畫卡，並強化門診就診預約引導。
* **Phase 51–52（已交付）：NHI400 解剖映射對齊與全庫 398 筆雙層深度稽核**
  - `scripts/build_nhi400_manifest.py`、`scripts/audit_manifest_anatomy.py` 與 `scripts/audit_db_visual_assets.py --strict` 建立「語意器官系統 + `visual_engine.js` `pmPickAnatomyDrawer()`」雙層稽核，確保 398 筆（320 筆 `pathology_mechanism`）零錯配。
  - `src/web/static/visual_engine.js` `PATHO_ORGAN_SYSTEMS` 補齊全部 15 個器官系統，並於 `src/visual/video_queue.py` `compute_ir_sha256()` 納入 `visual_engine.js` SHA-256 salt 連動增量快取。
* **Phase 53（已交付）：雙軌混合衛教系統與全庫 398 筆 `edu_json` 升級**
  - 新增 `care_redflag` 藍圖（`src/visual/blueprints.py`、`src/visual/ir.py`、`src/web/static/visual_engine.js` `drawCareRedflag()`，嚴格限縮於 `y <= 392` 避開字幕區）。
  - `visual_assets` 新增 `edu_json` / `edu_updated_at`（`src/visual/edu_schema.py`、`src/visual/edu_generator.py`、`scripts/generate_edu_batch.py`），鎖定 Phase 52 已核定 `organ_system` 與 `anatomy_target` 並完成全庫 398/398 筆生成與 398 支橫屏 MP4 重渲。
  - 新增 `GET /api/v1/visual/edu/{topic_key}`（`review_status = 'approved'` + `deep_mask_prices()`）與獨立可列印單張 `GET /edu/{topic_key}`（`src/api/app.py`、`src/web/static/edu.html`、`edu.js`）。

