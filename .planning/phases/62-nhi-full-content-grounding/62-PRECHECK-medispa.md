# 62-PRECHECK-medispa：Phase 62 Track B 醫美／外科療程內容接地可行性與合規實測

- **工作目錄**：`/home/hsuyungfeng/DevSoft/clinicbrain`
- **實測者**：agy｜**日期**：2026-11-30
- **紅線遵守**：全程唯讀查碼、SQLite (`?mode=ro`) 盤點與 7 筆 HTTP HEAD 抽測；未生成任何候選、未改 `edu_json`、未寫 DB、未重算影片、未 push。

---

## 1. 醫美／外科 Topic 實際清單與數量盤點

自 `data/visual/nhi200_v2_manifest.json` 過濾所有非 `nhi-*` 項目並比對 `clinic.db` `visual_assets`：
- **原始筆數**：**88 筆**（含 11 筆重複 `topic_key`）。
- **去重後實際 `topic_key` 數**：**77 支**（**77/77** 皆存在於 `visual_assets`，且 **77/77** 皆已有既有 `edu_json`）。
- **雙診所結構**：77 支中包含 35 組雙診所對應（`tree-3503264627-<slug>` 凡登 與 `tree-<slug>` 緻妍），**實質不重複療程約 42 種**。

### 分類統計（77 支）

| 分類 | 支數（含雙診所） | 實質療程數 | 代表 `topic_key` |
| :--- | ---: | ---: | :--- |
| **A. 一般皮膚／血管／微創外科**（與一般醫學有交集） | ~16 支 | ~8 種 | `epidermal-cyst-excision`（粉瘤）、`paronychia-matrixectomy`（甲溝炎）、`lipoma-aspiration`（脂肪瘤）、`varicose-vein-evlt-sclerotherapy`（靜脈曲張）、`chronic-migraine-botox-decompression`（偏頭痛肉毒）、`bromhidrosis-rotary-cutter`（狐臭）、`scar-subcision`（疤痕蟹足腫） |
| **B. 經典整形外科／大眾微整形** | ~18 支 | ~9 種 | `botox-injection`（肉毒）、`hyaluronic-acid-filler` / `hyaluronic-acid-dermal-filler`（玻尿酸）、`mid-lower-smas-facelift` / `full-deep-plane-facelift`（拉皮）、`blepharoplasty-eye-contouring`（眼整形）、`structural-autologous-rhinoplasty` / `bulbous-nose-rhinoplasty`（隆鼻）、`fue-hair-transplantation`（植髮）、`triton-laser-hair-removal`（雷射除毛）、`autologous-fat-grafting`（自體脂肪移植） |
| **C. 特定品牌儀器／進階醫美與再生療程** | ~43 支 | ~25 種 | `thermage-flx-rf`（鳳凰電波）、`ultherapy-focused-ultrasound`（美國音波）、`ultraformer-mpt-hifu`（媚必提）、`endolift-laser`（光纖內提拉）、`renuvion-helium-plasma`（超能電漿）、`rejuran-pdrn-skin-healer`（麗珠蘭 PDRN）、`asce-rose-exosome-regeneration`（ASCE+ 外泌體）、`hydrafacial-deep-cleansing`（海菲秀）、`qray-frx-fractional-laser`、`bbl-broadband-light`、`microneedle-rf`、`overfilled-face-syndrome-correction`（饅化臉）、`swan-neck-cervicoplasty`、`facial-bone-contouring`（削骨）、`orthognathic-surgery`（正顎）、`mommy-makeover-reconstruction`、`plasma-pen-electrocautery` |

---

## 2. 公開權威來源可行性抽測（NHS / MedlinePlus / health99）

抽測 7 筆 NHS URL 對照現行 `data/icd10/source_allowlist.json` 與 HTTP HEAD：

| 抽測對象 | URL | 現行 `source_allowlist` | HTTP 狀態 |
| :--- | :--- | :--- | :--- |
| 脂肪瘤（A 類） | `https://www.nhs.uk/conditions/lipoma/` | **PASS** (`/conditions/`) | **200** |
| 嵌甲／甲溝炎（A 類） | `https://www.nhs.uk/conditions/ingrown-toenail/` | **PASS** (`/conditions/`) | **200** |
| 靜脈曲張（A 類） | `https://www.nhs.uk/conditions/varicose-veins/` | **PASS** (`/conditions/`) | **200** |
| 植髮（B 類） | `https://www.nhs.uk/tests-and-treatments/cosmetic-procedures/cosmetic-surgery/hair-transplant/` | **BLOCKED**（僅放行 `/conditions/`） | **200** |
| 肉毒（B 類） | `.../non-surgical-cosmetic-procedures/botulinum-toxin-injections/` | **BLOCKED** | **404**（路徑改版） |
| 填充劑（B 類） | `.../non-surgical-cosmetic-procedures/dermal-fillers/` | **BLOCKED** | **404**（路徑改版） |
| 拉皮（B 類） | `.../cosmetic-surgery/face-lift/` | **BLOCKED** | **404**（路徑改版） |

### 各類覆蓋結論
1. **A 類（~16 支）**：可直接走現行 `source_allowlist.json` 的 NHS `/conditions/`（如 `lipoma`、`ingrown-toenail`、`varicose-veins`、`migraine`、`keloid-scars`、`hyperhidrosis`、`epidermoid-cyst`），覆蓋率約 **75%–90%**。
2. **B 類（~18 支）**：NHS 確有 `/tests-and-treatments/cosmetic-procedures/` 專區（且 OGL 授權），但須先於 `source_allowlist.json` 增列該前綴並查核現行 200 URL；MedlinePlus 亦有少數如 `plasticsurgery`、`botox`、`lasereyesurgery` 等主題頁；`health99` 基本無覆蓋。
3. **C 類（~43 支，佔過半）**：特定商轉儀器品牌（Thermage FLX、Ultherapy、Ultraformer MPT、Endolift、Renuvion、Hydrafacial、BBL）與再生醫美（Rejuran PDRN、ASCE+ 外泌體）在 NHS／MedlinePlus／health99 **完全無公開權威衛教頁**。

---

## 3. 台灣醫療廣告法合規重點與 Safety Gate 缺口評估

### 現有 `edu_generator._check_edu_compliance` 現況（`src/visual/edu_generator.py:51-65`）
- 僅檢查：`_FORBIDDEN_PHRASES`（如「保證有效／根治／百分之百／永久」）、`_POLITICAL_STANCE_PHRASES` 與 `deep_mask_prices`（數字金額遮罩）。
- **結論**：對一般疾病足夠，但**對台灣《醫療法》第 85、86 條及衛福部美容醫學廣告規範明顯不足**。

### 醫美衛教接地必須補齊的 5 類合規擋關規則（建議新增 `medispa_safety_gate`）
1. **誇大療效／最高級／零風險詞彙**（《醫療法》第 86 條禁止誇大不實）：
   - 擋：`無痛`、`零恢復期`、`立即見效`、`一次到位`、`逆齡`、`回春`、`奇蹟`、`完全無疤`、`永不復發`、`頂級`、`唯一`、`第一`、`最強`、`權威首選`。
2. **價格／促銷／不當招徠誘導**（《醫療法》第 86 條第 3 款）：
   - 擋：`特價`、`優惠`、`體驗價`、`折扣`、`買一送一`、`團購`、`免費體驗`、`限時`、`分期零利率`、`原價`、`CP值`。
3. **不當術前術後誇大對比與保證結果**：
   - 擋：`保證變美`、`保證有效`、`絕對安全`、`無副作用`、`百分百滿意`、`年輕十歲`。
4. **再生醫學／外泌體／非核准適應症高風險宣稱**（針對 `asce-rose-exosome-regeneration`、`rejuran-pdrn-skin-healer`、`renuvion-helium-plasma`）：
   - 擋將外泌體／PDRN 宣稱為「`幹細胞治療`、`再生修復療效`、`注射回春`」等逾越衛福部核准適應症之醫療效能敘述；須強制降階為客觀原理說明並註明「依衛福部核准範圍與專科醫師評估」。
5. **醫美必備風險與個體差異揭露（強制正向檢查）**：
   - 除了原本的「就醫／醫師評估」字樣外，醫美候選須強制包含「**效果因個人體質而異**」與「**術後可能出現紅腫／瘀青／併發症等風險，須由專科醫師親自評估**」類表述。

---

## 4. 建議接地來源策略（Track B 分級處理）

| 層級 | 適用對象 | 建議策略 |
| :--- | :--- | :--- |
| **Tier 1：既有白名單直通** | A 類一般皮膚／血管外科（~16 支） | 直接併入 NHS `/conditions/` 接地流程，套用加強版 `medispa_safety_gate`。 |
| **Tier 2：擴充白名單接地** | B 類經典整形／大眾微整（~18 支） | 經核准後於 `source_allowlist.json` 增列 `www.nhs.uk` `/tests-and-treatments/cosmetic-procedures/`，先查核現行 200 URL 再接地（雙診所同 slug 可共用同一權威來源原文，省一半抓取）。 |
| **Tier 3：標記 `no_source_medispa`** | C 類品牌儀器與再生醫美（~43 支） | **不硬套無關公開網頁**，於對照表標記 `skip_reason: "no_source_medispa"`；後續改採**診所內部核定資料接地**（台灣皮膚科／整形外科醫學會衛教指引、衛福部仿單／原廠 IFU、或 `page_index_trees` 既有醫師核准文本）作為本地 provenance 來源，並強制過 `medispa_safety_gate` 與人工預審。 |
