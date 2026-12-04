-- Phase 66 草案：僅新增 Phase 64/65 的表與索引，全部 IF NOT EXISTS。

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
);;
