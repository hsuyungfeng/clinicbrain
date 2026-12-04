-- Taiwan Clinic Medical PageIndex RAG System - SQLite Schema
-- Phase 01: Foundation - SQLite clinic schema + seed from OriginalData CSV/ODS

-- Enable WAL mode for better concurrent access
PRAGMA journal_mode=WAL;

-- ========================================
-- General Layer Tables (Read-only, auto-updated from NHI)
-- ========================================

-- Drugs table - 377K+ Taiwan NHI drug items
CREATE TABLE IF NOT EXISTS drugs (
    code TEXT PRIMARY KEY,           -- 藥品代碼 (e.g., AC55556100)
    atc_code TEXT,                   -- ATC代碼 (e.g., N05AL05)
    classification TEXT,             -- 分類分組名稱 (e.g., "AMISULPRIDE , 一般錠劑膠囊劑 , 200.00 MG")
    dosage_form TEXT,                -- 劑型 (e.g., 錠劑)
    compound_type TEXT,              -- 單複方 (e.g., 單方)
    ingredient TEXT,                 -- 成分 (e.g., AMISULPRIDE 200 MG)
    payment_price TWN,               -- 支付價 (e.g., 13.5)
    effective_start DATE,            -- 有效起日 (e.g., 1140401)
    effective_end DATE,              -- 有效迄日 (e.g., 9991231)
    change_indicator TEXT,           -- 異動
    chinese_name TEXT,               -- 藥品中文名稱 (e.g., "信東"安復寧錠 200 毫克)
    fda_link TEXT,                   -- 藥品代碼超連結
    drug_category TEXT,              -- 藥品分類 (e.g., BA/BE學名藥)
    english_name TEXT,               -- 藥品英文名稱 (e.g., Amsulpin Tablets 200mg)
    manufacturer TEXT,               -- 藥商 (e.g., 信東生技股份有限公司)
    specification_unit TEXT,         -- 規格單位
    specification_quantity TEXT,     -- 規格量
    coverage_rules TEXT,             -- 給付規定
    ai_note TEXT,                    -- AI-note (from drug CSV)
    otc_name_chinese TEXT,           -- 台灣俗名 (derived: 乙醯胺酚→普拿疼的乙醯胺酚)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Service items table - 42K+ Taiwan medical service items
CREATE TABLE IF NOT EXISTS service_items (
    code TEXT PRIMARY KEY,           -- 診療項目代碼 (e.g., 00304C)
    points INTEGER,                  -- 健保支付點數 (e.g., 200)
    effective_start DATE,            -- 生效起日 (e.g., 20160401)
    effective_end DATE,              -- 生效迄日 (e.g., 29101231)
    english_name TEXT,               -- 英文項目名稱
    chinese_name TEXT,               -- 中文項目名稱
    payment_rules TEXT,              -- 支付規定
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ICD-10-PCS codes table (from ICD ODS file)
CREATE TABLE IF NOT EXISTS icd10_pcs (
    code TEXT PRIMARY KEY,           -- ICD-10-PCS code
    description TEXT,                -- Code description
    category TEXT,                   -- Category (e.g., 環境, 伤害)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ========================================
-- Clinic-Specific Layer Tables (Writeable, per-clinic data)
-- ========================================

-- Clinic information table
CREATE TABLE IF NOT EXISTS clinic_info (
    clinic_id TEXT PRIMARY KEY,      -- Unique clinic identifier (e.g., "3503190424")
    name TEXT NOT NULL,              -- Clinic name (e.g., 緻妍外科診所)
    phone TEXT,                      -- Phone number
    address TEXT,                    -- Full address
    website TEXT,                    -- Website URL
    opening_date DATE,              -- Opening date
    clinic_type TEXT,                -- Type (e.g., 醫美診所, 牙科診所, 復健科診所)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Clinic hours table (weekly schedule)
CREATE TABLE IF NOT EXISTS clinic_hours (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clinic_id TEXT NOT NULL,
    day_of_week TEXT NOT NULL,       -- 星期一 to 星期日
    morning_start TEXT,              -- 早上開始時間 (e.g., 09:00)
    morning_end TEXT,                -- 早上結束時間
    afternoon_start TEXT,            -- 下午開始時間
    afternoon_end TEXT,              -- 下午結束時間
    evening_start TEXT,              -- 晚上開始時間 (if applicable)
    evening_end TEXT,                -- 晚上結束時間
    is_open BOOLEAN DEFAULT 1,       -- 是否開診
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (clinic_id) REFERENCES clinic_info(clinic_id)
);

-- Clinic custom notes table (for clinical reasoning trees)
CREATE TABLE IF NOT EXISTS clinic_custom_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clinic_id TEXT NOT NULL,
    section TEXT NOT NULL,           -- pre_op, procedure, post_op_short, maintenance
    note TEXT NOT NULL,              -- Physician's custom note
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (clinic_id) REFERENCES clinic_info(clinic_id)
);

-- ========================================
-- PageIndex Tables (Clinical Reasoning Trees)
-- ========================================

-- PageIndex trees table - Clinical reasoning trees for medical procedures
CREATE TABLE IF NOT EXISTS page_index_trees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id TEXT UNIQUE,              -- Document identifier (e.g., procedure name slug)
    title TEXT,                      -- 療程標題/中文全名（Phase 21 新增，供管理介面與檢索呈現）
    clinic_id TEXT REFERENCES clinic_info(clinic_id),  -- 所屬診所（2026-09-22 Phase 04 新增；原本診所身份只靠 doc_id 字串前綴表達，是技術債）
    category TEXT NOT NULL,          -- 'special' or 'general'
    pre_op TEXT,                     -- 術前須知與禁忌 (Pre-op instructions)
    pre_op_physician_notes TEXT,     -- 醫師權威指令 (Pre-op physician notes)
    procedure TEXT,                  -- 療程步驟與原理 (Procedure steps)
    procedure_physician_notes TEXT,  -- 醫師權威指令 (Procedure physician notes)
    post_op_short TEXT,              -- 術後立即照護 (Immediate post-op care)
    post_op_short_physician_notes TEXT, -- 醫師權威指令 (Post-op physician notes)
    maintenance TEXT,                -- 長期維持與保養 (Long-term maintenance)
    maintenance_physician_notes TEXT, -- 醫師權威指令 (Maintenance physician notes)
    summary_text TEXT,               -- Combined summary for FTS
    version TEXT DEFAULT '2.0',      -- Schema version (format version, not content revision)
    source_type TEXT DEFAULT 'manual', -- 'manual'（人工手寫）| 'llm_generated'（LLM 生成）| 'clinic_upload'（診所上傳擷取）
    content_version INTEGER NOT NULL DEFAULT 1, -- 內容修訂版本號，每次實質內容變更遞增
    needs_regeneration BOOLEAN NOT NULL DEFAULT 0, -- 標記為過時/待夜間批次重新生成
    review_status TEXT NOT NULL DEFAULT 'approved' CHECK (review_status IN ('pending', 'approved', 'rejected')), -- 審核狀態（預設 approved，自動提煉指定 pending）
    reviewed_at TIMESTAMP,           -- 審核時間
    reviewed_by TEXT,                -- 審核人/醫師識別碼
    indexed_at TIMESTAMP,            -- When indexed
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ========================================
-- FTS5 Virtual Tables (Full-Text Search)
-- ========================================

-- FTS5 for drugs table (trigram tokenizer: only CJK-viable option in FTS5,
-- since unicode61 does not segment Chinese text into meaningful tokens)
CREATE VIRTUAL TABLE IF NOT EXISTS drugs_fts USING fts5(
    code,
    chinese_name,
    english_name,
    ingredient,
    otc_name_chinese,
    content='drugs',
    content_rowid='rowid',
    tokenize='trigram'
);

-- FTS5 for service items
CREATE VIRTUAL TABLE IF NOT EXISTS service_items_fts USING fts5(
    code,
    chinese_name,
    english_name,
    content='service_items',
    content_rowid='rowid',
    tokenize='trigram'
);

-- FTS5 for page_index_trees (clinical reasoning trees)
CREATE VIRTUAL TABLE IF NOT EXISTS page_index_fts USING fts5(
    summary_text,
    content='page_index_trees',
    content_rowid='id',
    tokenize='trigram'
);

-- ========================================
-- Indexes for Performance
-- ========================================

-- Drug table indexes
CREATE INDEX IF NOT EXISTS idx_drugs_atc ON drugs(atc_code);
CREATE INDEX IF NOT EXISTS idx_drugs_ingredient ON drugs(ingredient);
CREATE INDEX IF NOT EXISTS idx_drugs_chinese_name ON drugs(chinese_name);

-- Service items indexes
CREATE INDEX IF NOT EXISTS idx_service_items_chinese_name ON service_items(chinese_name);

-- Clinic hours index
CREATE INDEX IF NOT EXISTS idx_clinic_hours_clinic_id ON clinic_hours(clinic_id);

-- PageIndex trees indexes
CREATE INDEX IF NOT EXISTS idx_page_index_category ON page_index_trees(category);
CREATE INDEX IF NOT EXISTS idx_page_index_doc_id ON page_index_trees(doc_id);
CREATE INDEX IF NOT EXISTS idx_page_index_needs_regeneration ON page_index_trees(needs_regeneration);

-- ========================================
-- Triggers for FTS Updates
-- ========================================

-- Trigger for drugs FTS updates
CREATE TRIGGER IF NOT EXISTS drugs_ai AFTER INSERT ON drugs BEGIN
    INSERT INTO drugs_fts(rowid, code, chinese_name, english_name, ingredient, otc_name_chinese)
    VALUES (new.rowid, new.code, new.chinese_name, new.english_name, new.ingredient, new.otc_name_chinese);
END;

CREATE TRIGGER IF NOT EXISTS drugs_ad AFTER DELETE ON drugs BEGIN
    INSERT INTO drugs_fts(drugs_fts, rowid, code, chinese_name, english_name, ingredient, otc_name_chinese)
    VALUES ('delete', old.rowid, old.code, old.chinese_name, old.english_name, old.ingredient, old.otc_name_chinese);
END;

CREATE TRIGGER IF NOT EXISTS drugs_au AFTER UPDATE ON drugs BEGIN
    INSERT INTO drugs_fts(drugs_fts, rowid, code, chinese_name, english_name, ingredient, otc_name_chinese)
    VALUES ('delete', old.rowid, old.code, old.chinese_name, old.english_name, old.ingredient, old.otc_name_chinese);
    INSERT INTO drugs_fts(rowid, code, chinese_name, english_name, ingredient, otc_name_chinese)
    VALUES (new.rowid, new.code, new.chinese_name, new.english_name, new.ingredient, new.otc_name_chinese);
END;

-- Trigger for service_items FTS updates
CREATE TRIGGER IF NOT EXISTS service_items_ai AFTER INSERT ON service_items BEGIN
    INSERT INTO service_items_fts(rowid, code, chinese_name, english_name)
    VALUES (new.rowid, new.code, new.chinese_name, new.english_name);
END;

CREATE TRIGGER IF NOT EXISTS service_items_ad AFTER DELETE ON service_items BEGIN
    INSERT INTO service_items_fts(service_items_fts, rowid, code, chinese_name, english_name)
    VALUES ('delete', old.rowid, old.code, old.chinese_name, old.english_name);
END;

CREATE TRIGGER IF NOT EXISTS service_items_au AFTER UPDATE ON service_items BEGIN
    INSERT INTO service_items_fts(service_items_fts, rowid, code, chinese_name, english_name)
    VALUES ('delete', old.rowid, old.code, old.chinese_name, old.english_name);
    INSERT INTO service_items_fts(rowid, code, chinese_name, english_name)
    VALUES (new.rowid, new.code, new.chinese_name, new.english_name);
END;

-- Trigger for page_index_trees FTS updates
-- 注意：updated_at 刻意不用 trigger 自動維護（避免 UPDATE trigger 內再次
-- UPDATE 自身資料表造成的遞迴風險），改由應用層寫入時明確帶入 CURRENT_TIMESTAMP。
CREATE TRIGGER IF NOT EXISTS page_index_ai AFTER INSERT ON page_index_trees BEGIN
    INSERT INTO page_index_fts(rowid, summary_text)
    VALUES (new.id, new.summary_text);
END;

CREATE TRIGGER IF NOT EXISTS page_index_ad AFTER DELETE ON page_index_trees BEGIN
    INSERT INTO page_index_fts(page_index_fts, rowid, summary_text)
    VALUES ('delete', old.id, old.summary_text);
END;

CREATE TRIGGER IF NOT EXISTS page_index_au AFTER UPDATE ON page_index_trees BEGIN
    INSERT INTO page_index_fts(page_index_fts, rowid, summary_text)
    VALUES ('delete', old.id, old.summary_text);
    INSERT INTO page_index_fts(rowid, summary_text)
    VALUES (new.id, new.summary_text);
END;

-- ========================================
-- FAQ Cache Table (Document Ingestion Q&A)
-- review_status 欄位（pending/approved/rejected）：LLM 生成預設 pending 需審核，手寫與診所上傳預設 approved
-- ========================================

CREATE TABLE IF NOT EXISTS faq_cache (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clinic_id TEXT REFERENCES clinic_info(clinic_id),
    topic_key TEXT,           -- 對應療程/主題 slug，NULL = 通用醫療
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    category TEXT NOT NULL,   -- 'special' or 'general'
    source_type TEXT DEFAULT 'manual',  -- 'manual' | 'llm_generated' | 'clinic_upload' | 'soap_distilled'
    content_version INTEGER NOT NULL DEFAULT 1,
    needs_regeneration BOOLEAN NOT NULL DEFAULT 0,
    review_status TEXT NOT NULL DEFAULT 'approved' CHECK (review_status IN ('pending', 'approved', 'rejected')), -- 審核狀態（預設 approved 讓既有/手寫/診所上傳內容零回歸；llm_generated 於寫入時明確指定 pending）
    reviewed_at TIMESTAMP,    -- 審核時間
    metadata TEXT,            -- 溯源元資料 JSON（soap_distilled 使用：參考病歷筆數、標的疾病；不得含病患個資）
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(clinic_id, topic_key, question)
);

-- FTS5 for faq_cache (trigram tokenizer for CJK matching)
CREATE VIRTUAL TABLE IF NOT EXISTS faq_cache_fts USING fts5(
    question,
    answer,
    content='faq_cache',
    content_rowid='id',
    tokenize='trigram'
);

-- FAQ Cache indexes
CREATE INDEX IF NOT EXISTS idx_faq_cache_clinic_id ON faq_cache(clinic_id);
CREATE INDEX IF NOT EXISTS idx_faq_cache_topic_key ON faq_cache(topic_key);
CREATE INDEX IF NOT EXISTS idx_faq_cache_category ON faq_cache(category);

-- Trigger for faq_cache FTS updates
CREATE TRIGGER IF NOT EXISTS faq_cache_ai AFTER INSERT ON faq_cache BEGIN
    INSERT INTO faq_cache_fts(rowid, question, answer)
    VALUES (new.id, new.question, new.answer);
END;

CREATE TRIGGER IF NOT EXISTS faq_cache_ad AFTER DELETE ON faq_cache BEGIN
    INSERT INTO faq_cache_fts(faq_cache_fts, rowid, question, answer)
    VALUES ('delete', old.id, old.question, old.answer);
END;

CREATE TRIGGER IF NOT EXISTS faq_cache_au AFTER UPDATE ON faq_cache BEGIN
    INSERT INTO faq_cache_fts(faq_cache_fts, rowid, question, answer)
    VALUES ('delete', old.id, old.question, old.answer);
    INSERT INTO faq_cache_fts(rowid, question, answer)
    VALUES (new.id, new.question, new.answer);
END;

-- ========================================
-- Sync Logs Table (Phase 05: Bidirectional API Sync)
-- ========================================

CREATE TABLE IF NOT EXISTS sync_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clinic_id TEXT REFERENCES clinic_info(clinic_id),
    sync_type TEXT NOT NULL,         -- 'export' | 'import'
    direction TEXT NOT NULL,         -- 'push' | 'pull'
    status TEXT NOT NULL,            -- 'success' | 'failed' | 'partial'
    record_count INTEGER DEFAULT 0,
    payload_summary TEXT,            -- 簡要摘要（嚴禁記錄病患個資與具體價格）
    error_message TEXT,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_sync_logs_clinic_id ON sync_logs(clinic_id);
CREATE INDEX IF NOT EXISTS idx_sync_logs_started_at ON sync_logs(started_at);

-- ========================================
-- Cache Stats Table (Phase 07: 快取優先查詢的匿名聚合統計)
-- 隱私保護原則：
-- 1. 僅存放日聚合計數，不存放任何問句全文、自由文字或個資。
-- 2. keyword 欄位僅限存放固定的系統路由關鍵字白名單。
-- 3. clinic_id 空字串代表未指定或無效診所。
-- ========================================

CREATE TABLE IF NOT EXISTS cache_stats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clinic_id TEXT NOT NULL DEFAULT '',
    stat_date TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK (outcome IN ('hit', 'miss', 'miss_keyword')),
    keyword TEXT NOT NULL DEFAULT '',
    count INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(clinic_id, stat_date, outcome, keyword)
);

CREATE INDEX IF NOT EXISTS idx_cache_stats_date ON cache_stats(stat_date);

-- ========================================
-- SOAP Records Tables (Phase 14: 臨床語音與 SOAP 紀錄擷取)
-- ========================================

CREATE TABLE IF NOT EXISTS soap_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clinic_id TEXT NOT NULL REFERENCES clinic_info(clinic_id),
    external_id TEXT NOT NULL,
    patient_token TEXT NOT NULL,
    subjective TEXT,
    objective TEXT,
    assessment TEXT,
    plan TEXT,
    raw_text TEXT NOT NULL,
    tags TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(clinic_id, external_id)
);

CREATE INDEX IF NOT EXISTS idx_soap_records_clinic_id ON soap_records(clinic_id);
CREATE INDEX IF NOT EXISTS idx_soap_records_external_id ON soap_records(external_id);
CREATE INDEX IF NOT EXISTS idx_soap_records_patient_token ON soap_records(patient_token);
CREATE INDEX IF NOT EXISTS idx_soap_records_created_at ON soap_records(created_at);

-- FTS5 for soap_records (trigram tokenizer for CJK matching)
CREATE VIRTUAL TABLE IF NOT EXISTS soap_records_fts USING fts5(
    subjective,
    objective,
    assessment,
    plan,
    tags,
    content='soap_records',
    content_rowid='id',
    tokenize='trigram'
);

-- Trigger for soap_records FTS updates
CREATE TRIGGER IF NOT EXISTS soap_records_ai AFTER INSERT ON soap_records BEGIN
    INSERT INTO soap_records_fts(rowid, subjective, objective, assessment, plan, tags)
    VALUES (new.id, new.subjective, new.objective, new.assessment, new.plan, new.tags);
END;

CREATE TRIGGER IF NOT EXISTS soap_records_ad AFTER DELETE ON soap_records BEGIN
    INSERT INTO soap_records_fts(soap_records_fts, rowid, subjective, objective, assessment, plan, tags)
    VALUES ('delete', old.id, old.subjective, old.objective, old.assessment, old.plan, old.tags);
END;

CREATE TRIGGER IF NOT EXISTS soap_records_au AFTER UPDATE ON soap_records BEGIN
    INSERT INTO soap_records_fts(soap_records_fts, rowid, subjective, objective, assessment, plan, tags)
    VALUES ('delete', old.id, old.subjective, old.objective, old.assessment, old.plan, old.tags);
    INSERT INTO soap_records_fts(rowid, subjective, objective, assessment, plan, tags)
    VALUES (new.id, new.subjective, new.objective, new.assessment, new.plan, new.tags);
END;

-- ========================================
-- Sample Data (for testing)
-- ========================================

-- clinic_info 的種子資料唯一權威來源是 src/pageindex/seed_clinic_info.py
-- （2026-09-22 Phase 04 修正：這裡原本也有一份重複的 INSERT OR IGNORE，
-- 跟 seed_clinic_info.py 各自維護同一筆資料，違反 AGENTS.md 2.2 節的
-- 單一寫入路徑原則——TASK-003 時 scripts/seed_database.py 與
-- seed_trees.py 就踩過這個雷。schema.sql 只保留表結構，不再內嵌資料）

-- Sample clinic hours (for testing)
INSERT OR IGNORE INTO clinic_hours (clinic_id, day_of_week, morning_start, morning_end, afternoon_start, afternoon_end)
VALUES 
('3503190424', '星期一', '09:00', '12:00', '13:30', '17:30'),
('3503190424', '星期二', '09:00', '12:00', '13:30', '17:30'),
('3503190424', '星期三', '09:00', '12:00', '13:30', '17:30'),
('3503190424', '星期四', '09:00', '12:00', '13:30', '17:30'),
('3503190424', '星期五', '09:00', '12:00', '13:30', '17:30'),
('3503190424', '星期六', '09:00', '12:00', NULL, NULL),
('3503190424', '星期日', NULL, NULL, NULL, NULL);

-- ===== visual_assets BEGIN =====
-- ========================================
-- Visual Explainer Cards Tables (Phase 29 & 31: 視覺解說卡與診所專屬動畫)
-- 說明：
-- 1. visual_assets 支援一般醫學（clinic_id IS NULL）與診所專屬（clinic_id NOT NULL）。
-- 2. review_status 預設為 pending，未經醫師審核通過絕不對外公開。
-- 3. visual_stats 僅記錄匿名點閱與完成次數，不記錄任何問句、IP 或個資。
-- ========================================

CREATE TABLE IF NOT EXISTS visual_assets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clinic_id TEXT REFERENCES clinic_info(clinic_id),
    topic_key TEXT NOT NULL,
    title TEXT NOT NULL,
    keywords TEXT NOT NULL,
    ir_json TEXT NOT NULL,
    source_type TEXT NOT NULL CHECK(source_type IN ('manual', 'llm_generated')),
    review_status TEXT NOT NULL DEFAULT 'pending' CHECK(review_status IN ('pending', 'approved', 'rejected')),
    reviewed_at TEXT,
    content_version INTEGER NOT NULL DEFAULT 1,
    metadata TEXT,
    template_override TEXT,
    edu_json TEXT,
    edu_updated_at TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(clinic_id, topic_key)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_visual_assets_general_topic ON visual_assets(topic_key) WHERE clinic_id IS NULL;
CREATE INDEX IF NOT EXISTS idx_visual_assets_clinic_id ON visual_assets(clinic_id);

CREATE TABLE IF NOT EXISTS visual_stats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_key TEXT NOT NULL,
    stat_date TEXT NOT NULL,
    event TEXT NOT NULL CHECK(event IN ('shown', 'completed')),
    count INTEGER NOT NULL DEFAULT 0,
    UNIQUE(topic_key, stat_date, event)
);

CREATE INDEX IF NOT EXISTS idx_visual_stats_date ON visual_stats(stat_date);
-- ===== visual_assets END =====

-- ===== nhi_catalog_1_400 BEGIN =====
CREATE TABLE IF NOT EXISTS nhi_catalog_1_400 (
    index_no INTEGER PRIMARY KEY,
    id TEXT UNIQUE NOT NULL,
    system TEXT NOT NULL,
    category TEXT NOT NULL,
    name TEXT NOT NULL,
    icd10 TEXT,
    alias TEXT,
    keywords TEXT,
    clinical_feature TEXT,
    topic_key TEXT NOT NULL,
    visual_available INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE VIRTUAL TABLE IF NOT EXISTS nhi_catalog_fts USING fts5(
    index_no UNINDEXED,
    name,
    icd10,
    alias,
    keywords,
    clinical_feature,
    tokenize='trigram'
);
-- ===== nhi_catalog_1_400 END =====

-- ===== Phase 54: 每日權威醫學新知巡檢與待審提案表 =====
CREATE TABLE IF NOT EXISTS knowledge_refresh_proposals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    target_type TEXT NOT NULL CHECK(target_type IN ('faq', 'tree', 'visual_edu')),
    target_key TEXT NOT NULL,
    clinic_id TEXT,
    title TEXT NOT NULL,
    source_url TEXT NOT NULL,
    source_domain TEXT NOT NULL,
    evidence_summary TEXT NOT NULL,
    diff_summary TEXT NOT NULL,
    current_snapshot TEXT NOT NULL,
    proposed_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending', 'approved', 'rejected')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    reviewed_at TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_refresh_proposals_pending
    ON knowledge_refresh_proposals(target_type, target_key)
    WHERE status = 'pending';

CREATE TABLE IF NOT EXISTS knowledge_refresh_log (
    target_type TEXT NOT NULL CHECK(target_type IN ('faq', 'tree', 'visual_edu')),
    target_key TEXT NOT NULL,
    last_verified_at TEXT NOT NULL,
    last_status TEXT NOT NULL CHECK(last_status IN ('unchanged', 'proposed', 'error')),
    last_source_url TEXT,
    PRIMARY KEY (target_type, target_key)
);

-- ===== Phase 64: 網路發現佇列表 =====
CREATE TABLE IF NOT EXISTS web_discovery_queue (
    url TEXT PRIMARY KEY,
    clinic_name TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'candidate',
    discovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_attempted_at TIMESTAMP,
    attempts INTEGER NOT NULL DEFAULT 0,
    priority REAL NOT NULL DEFAULT 0.0
);

-- ===== Phase 64-02: 來源訊號評分表 =====
CREATE TABLE IF NOT EXISTS source_signals (
    domain TEXT NOT NULL,
    page_type TEXT NOT NULL,
    topic_slug TEXT NOT NULL,
    approved INTEGER NOT NULL DEFAULT 0,
    rejected INTEGER NOT NULL DEFAULT 0,
    score REAL NOT NULL DEFAULT 0.5,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (domain, page_type, topic_slug)
);

-- ===== Phase 64-04: 事件驅動影片渲染佇列表 =====
CREATE TABLE IF NOT EXISTS video_render_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tree_id TEXT NOT NULL,
    content_version INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(tree_id, content_version)
);

-- ===== Phase 65-01: 網路研究快取表（含錯誤持久化） =====
CREATE TABLE IF NOT EXISTS web_research_cache (
    url TEXT PRIMARY KEY,
    clinic_name TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    last_crawled_at TEXT NOT NULL,
    status TEXT NOT NULL,
    faq_inserted INTEGER NOT NULL DEFAULT 0,
    trees_written INTEGER NOT NULL DEFAULT 0,
    errors TEXT NOT NULL DEFAULT '[]'
);

-- ===== Phase 65-03: FAQ 來源追溯表 =====
CREATE TABLE IF NOT EXISTS faq_provenance (
    faq_id INTEGER PRIMARY KEY,
    first_source_url TEXT NOT NULL,
    last_touch_url TEXT NOT NULL,
    touch_count INTEGER NOT NULL DEFAULT 1,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ===== Phase 65-02 Redesign: FAQ 語意分群關聯表 =====
CREATE TABLE IF NOT EXISTS faq_cluster_link (
    faq_id_a INTEGER NOT NULL,
    faq_id_b INTEGER NOT NULL,
    method TEXT NOT NULL,
    score REAL NOT NULL DEFAULT 0.0,
    judged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (faq_id_a, faq_id_b, method),
    CHECK (faq_id_a < faq_id_b)
);

-- ===== Phase 68-01: 醫師審核紀錄表 =====
CREATE TABLE IF NOT EXISTS faq_review_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    faq_id INTEGER NOT NULL,
    action TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    acted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);