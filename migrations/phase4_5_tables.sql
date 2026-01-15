-- Phase 4.5: Quality & Learning Loop (Failure-Aware Feedback Engine)
-- Database Migration Script
--
-- IMPORTANT: This system is DISABLED BY DEFAULT.
-- Enable via: UPDATE failure_feedback_configs SET enable_failure_feedback = TRUE WHERE category = 'your_category';
--
-- This script creates the tables required for Phase 4.5:
-- - failure_events: Captured failure signals
-- - failure_attributions: Maps failures to content entities
-- - penalty_scores: Accumulated penalty scores
-- - failure_feedback_configs: Per-category configuration

-- ============================================================================
-- failure_events - Captured failure signals
-- ============================================================================
CREATE TABLE IF NOT EXISTS failure_events (
    id SERIAL PRIMARY KEY,
    video_id VARCHAR(32) NOT NULL,
    category VARCHAR(64) NOT NULL,
    failure_type VARCHAR(64) NOT NULL,
    failure_subtype VARCHAR(64),
    severity FLOAT NOT NULL,
    confidence FLOAT DEFAULT 1.0,
    detected_at TIMESTAMP DEFAULT NOW(),
    hours_since_upload INTEGER,
    metrics_snapshot JSONB,
    explanation TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_failure_events_video ON failure_events(video_id);
CREATE INDEX IF NOT EXISTS ix_failure_events_category ON failure_events(category);
CREATE INDEX IF NOT EXISTS ix_failure_events_type ON failure_events(failure_type);
CREATE INDEX IF NOT EXISTS ix_failure_events_video_type ON failure_events(video_id, failure_type);
CREATE INDEX IF NOT EXISTS ix_failure_events_category_type ON failure_events(category, failure_type);

-- ============================================================================
-- failure_attributions - Maps failures to content entities
-- ============================================================================
CREATE TABLE IF NOT EXISTS failure_attributions (
    id SERIAL PRIMARY KEY,
    failure_event_id INTEGER NOT NULL REFERENCES failure_events(id),
    video_id VARCHAR(32) NOT NULL,
    category VARCHAR(64) NOT NULL,

    -- Structure attribution
    structure_template VARCHAR(256),
    structure_blame FLOAT DEFAULT 0.0,

    -- Hook attribution
    hook_type VARCHAR(64),
    hook_blame FLOAT DEFAULT 0.0,

    -- Title attribution
    title_pattern VARCHAR(256),
    title_blame FLOAT DEFAULT 0.0,

    -- Computed penalties
    structure_penalty FLOAT DEFAULT 0.0,
    hook_penalty FLOAT DEFAULT 0.0,
    title_penalty FLOAT DEFAULT 0.0,

    -- Metadata
    confidence FLOAT DEFAULT 1.0,
    attribution_reason TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_failure_attr_event ON failure_attributions(failure_event_id);
CREATE INDEX IF NOT EXISTS ix_failure_attr_video ON failure_attributions(video_id);

-- ============================================================================
-- penalty_scores - Accumulated penalty scores
-- ============================================================================
CREATE TABLE IF NOT EXISTS penalty_scores (
    id SERIAL PRIMARY KEY,
    category VARCHAR(64) NOT NULL,
    entity_type VARCHAR(32) NOT NULL,  -- 'structure', 'hook', or 'title'
    entity_key VARCHAR(256) NOT NULL,

    -- Penalty metrics
    penalty_score FLOAT DEFAULT 0.0,
    ema_penalty FLOAT DEFAULT 0.0,
    sample_count INTEGER DEFAULT 0,

    -- Failure breakdown
    failure_type_counts JSONB,

    -- Timestamps
    last_updated TIMESTAMP DEFAULT NOW(),
    last_failure_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW(),

    CONSTRAINT uq_penalty_cat_type_key UNIQUE (category, entity_type, entity_key)
);

CREATE INDEX IF NOT EXISTS ix_penalty_scores_category ON penalty_scores(category);
CREATE INDEX IF NOT EXISTS ix_penalty_scores_cat_type ON penalty_scores(category, entity_type);
CREATE INDEX IF NOT EXISTS ix_penalty_scores_penalty ON penalty_scores(category, penalty_score);

-- ============================================================================
-- failure_feedback_configs - Per-category configuration
-- ============================================================================
CREATE TABLE IF NOT EXISTS failure_feedback_configs (
    id SERIAL PRIMARY KEY,
    category VARCHAR(64) UNIQUE NOT NULL,

    -- Master switch - DISABLED BY DEFAULT
    enable_failure_feedback BOOLEAN DEFAULT FALSE,

    -- Detection thresholds
    ctr_failure_threshold FLOAT DEFAULT 0.02,
    retention_3s_failure_threshold FLOAT DEFAULT 0.30,
    watch_ratio_failure_threshold FLOAT DEFAULT 0.20,
    velocity_stall_threshold FLOAT DEFAULT 0.5,

    -- Attribution weights
    blame_structure_default FLOAT DEFAULT 0.40,
    blame_hook_default FLOAT DEFAULT 0.40,
    blame_title_default FLOAT DEFAULT 0.20,

    -- Penalty accumulation
    min_failure_samples INTEGER DEFAULT 5,
    max_penalty_per_update FLOAT DEFAULT 0.05,
    penalty_ema_alpha FLOAT DEFAULT 0.1,

    -- Pattern fatigue detection
    hook_overuse_threshold INTEGER DEFAULT 10,
    title_pattern_fatigue_threshold INTEGER DEFAULT 5,

    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- ============================================================================
-- Insert default configs (ALL DISABLED BY DEFAULT)
-- ============================================================================
INSERT INTO failure_feedback_configs (category, enable_failure_feedback) VALUES
    ('cooking', FALSE),
    ('fitness', FALSE),
    ('fortune', FALSE),
    ('productivity', FALSE),
    ('finance', FALSE),
    ('tech', FALSE),
    ('health', FALSE),
    ('education', FALSE)
ON CONFLICT (category) DO NOTHING;

-- ============================================================================
-- Rollback Script (run to undo migration)
-- ============================================================================
-- DROP TABLE IF EXISTS failure_feedback_configs;
-- DROP TABLE IF EXISTS penalty_scores;
-- DROP TABLE IF EXISTS failure_attributions;
-- DROP TABLE IF EXISTS failure_events;

-- ============================================================================
-- Enable failure feedback for a category (run manually when ready)
-- ============================================================================
-- UPDATE failure_feedback_configs
-- SET enable_failure_feedback = TRUE, updated_at = NOW()
-- WHERE category = 'your_category';
