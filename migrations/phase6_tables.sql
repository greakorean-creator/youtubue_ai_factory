-- Phase 6: Performance Feedback & Attribution Engine
-- Database Migration Script
--
-- This script creates the tables required for Phase 6:
-- - uploaded_videos: Links generated content to uploaded YouTube videos
-- - video_performance_snapshots: Periodic performance metrics
-- - structure_scores: Performance-weighted structure template scores
-- - hook_scores: Performance-weighted hook type scores
-- - title_pattern_scores: Performance-weighted title pattern scores
-- - attribution_logs: Audit trail for attribution calculations
-- - feedback_configs: Per-category configuration

-- ============================================================================
-- uploaded_videos - Links generated content to uploaded YouTube videos
-- ============================================================================
CREATE TABLE IF NOT EXISTS uploaded_videos (
    id SERIAL PRIMARY KEY,
    candidate_content_id INTEGER NOT NULL REFERENCES candidate_contents(id),
    youtube_video_id VARCHAR(32) UNIQUE NOT NULL,
    uploaded_at TIMESTAMP NOT NULL,
    channel_id VARCHAR(64),
    structure_template VARCHAR(256),
    hook_type VARCHAR(64),
    title_pattern VARCHAR(256),
    category VARCHAR(64),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_uploaded_videos_candidate ON uploaded_videos(candidate_content_id);
CREATE INDEX IF NOT EXISTS ix_uploaded_videos_youtube ON uploaded_videos(youtube_video_id);
CREATE INDEX IF NOT EXISTS ix_uploaded_videos_category_uploaded ON uploaded_videos(category, uploaded_at);

-- ============================================================================
-- video_performance_snapshots - Periodic performance metrics
-- ============================================================================
CREATE TABLE IF NOT EXISTS video_performance_snapshots (
    id SERIAL PRIMARY KEY,
    video_id VARCHAR(32) NOT NULL,
    hours_since_upload INTEGER NOT NULL,
    views INTEGER DEFAULT 0,
    retention_3s FLOAT,
    avg_watch_ratio FLOAT,
    engagement_rate FLOAT,
    likes INTEGER DEFAULT 0,
    comments INTEGER DEFAULT 0,
    shares INTEGER DEFAULT 0,
    view_velocity FLOAT,
    created_at TIMESTAMP DEFAULT NOW(),
    CONSTRAINT uq_perf_video_hours UNIQUE (video_id, hours_since_upload)
);

CREATE INDEX IF NOT EXISTS ix_perf_snapshot_video ON video_performance_snapshots(video_id);
CREATE INDEX IF NOT EXISTS ix_perf_snapshot_video_hours ON video_performance_snapshots(video_id, hours_since_upload);

-- ============================================================================
-- structure_scores - Performance-weighted structure template scores
-- ============================================================================
CREATE TABLE IF NOT EXISTS structure_scores (
    id SERIAL PRIMARY KEY,
    category VARCHAR(64) NOT NULL,
    structure_template VARCHAR(256) NOT NULL,
    score FLOAT DEFAULT 50.0,
    confidence FLOAT DEFAULT 0.0,
    sample_count INTEGER DEFAULT 0,
    cumulative_credit FLOAT DEFAULT 0.0,
    ema_score FLOAT DEFAULT 50.0,
    last_updated TIMESTAMP DEFAULT NOW(),
    decay_applied_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW(),
    CONSTRAINT uq_struct_cat_template UNIQUE (category, structure_template)
);

CREATE INDEX IF NOT EXISTS ix_structure_scores_category ON structure_scores(category);
CREATE INDEX IF NOT EXISTS ix_structure_scores_cat_score ON structure_scores(category, score);

-- ============================================================================
-- hook_scores - Performance-weighted hook type scores
-- ============================================================================
CREATE TABLE IF NOT EXISTS hook_scores (
    id SERIAL PRIMARY KEY,
    category VARCHAR(64) NOT NULL,
    hook_type VARCHAR(64) NOT NULL,
    score FLOAT DEFAULT 50.0,
    confidence FLOAT DEFAULT 0.0,
    sample_count INTEGER DEFAULT 0,
    cumulative_credit FLOAT DEFAULT 0.0,
    ema_score FLOAT DEFAULT 50.0,
    last_updated TIMESTAMP DEFAULT NOW(),
    decay_applied_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW(),
    CONSTRAINT uq_hook_cat_type UNIQUE (category, hook_type)
);

CREATE INDEX IF NOT EXISTS ix_hook_scores_category ON hook_scores(category);
CREATE INDEX IF NOT EXISTS ix_hook_scores_cat_score ON hook_scores(category, score);

-- ============================================================================
-- title_pattern_scores - Performance-weighted title pattern scores
-- ============================================================================
CREATE TABLE IF NOT EXISTS title_pattern_scores (
    id SERIAL PRIMARY KEY,
    category VARCHAR(64) NOT NULL,
    pattern_signature VARCHAR(256) NOT NULL,
    score FLOAT DEFAULT 50.0,
    confidence FLOAT DEFAULT 0.0,
    sample_count INTEGER DEFAULT 0,
    cumulative_credit FLOAT DEFAULT 0.0,
    ema_score FLOAT DEFAULT 50.0,
    example_titles JSONB,
    last_updated TIMESTAMP DEFAULT NOW(),
    decay_applied_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW(),
    CONSTRAINT uq_title_cat_pattern UNIQUE (category, pattern_signature)
);

CREATE INDEX IF NOT EXISTS ix_title_pattern_scores_category ON title_pattern_scores(category);
CREATE INDEX IF NOT EXISTS ix_title_pattern_scores_cat_score ON title_pattern_scores(category, score);

-- ============================================================================
-- attribution_logs - Audit trail for attribution calculations
-- ============================================================================
CREATE TABLE IF NOT EXISTS attribution_logs (
    id SERIAL PRIMARY KEY,
    video_id VARCHAR(32) NOT NULL,
    category VARCHAR(64) NOT NULL,
    nps_score FLOAT,
    hours_since_upload INTEGER,
    structure_template VARCHAR(256),
    structure_credit FLOAT,
    hook_type VARCHAR(64),
    hook_credit FLOAT,
    title_pattern VARCHAR(256),
    title_credit FLOAT,
    is_outlier BOOLEAN DEFAULT FALSE,
    outlier_reason VARCHAR(256),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_attribution_log_video ON attribution_logs(video_id);
CREATE INDEX IF NOT EXISTS ix_attribution_log_video_created ON attribution_logs(video_id, created_at);

-- ============================================================================
-- feedback_configs - Per-category configuration for NPS and attribution
-- ============================================================================
CREATE TABLE IF NOT EXISTS feedback_configs (
    id SERIAL PRIMARY KEY,
    category VARCHAR(64) UNIQUE NOT NULL,

    -- NPS weights (should sum to 1.0)
    weight_retention_3s FLOAT DEFAULT 0.30,
    weight_avg_watch_ratio FLOAT DEFAULT 0.30,
    weight_engagement_rate FLOAT DEFAULT 0.20,
    weight_view_acceleration FLOAT DEFAULT 0.20,

    -- Attribution splits (should sum to 1.0)
    attribution_structure FLOAT DEFAULT 0.40,
    attribution_hook FLOAT DEFAULT 0.40,
    attribution_title FLOAT DEFAULT 0.20,

    -- EMA config
    ema_alpha FLOAT DEFAULT 0.1,
    min_samples_for_confidence INTEGER DEFAULT 5,
    decay_days INTEGER DEFAULT 30,

    -- Outlier detection
    outlier_std_threshold FLOAT DEFAULT 3.0,
    max_score_change_per_cycle FLOAT DEFAULT 10.0,

    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- ============================================================================
-- Insert default configs for common categories
-- ============================================================================
INSERT INTO feedback_configs (category) VALUES
    ('cooking'),
    ('fitness'),
    ('fortune'),
    ('productivity'),
    ('finance'),
    ('tech'),
    ('health'),
    ('education')
ON CONFLICT (category) DO NOTHING;

-- ============================================================================
-- Rollback Script (run to undo migration)
-- ============================================================================
-- DROP TABLE IF EXISTS feedback_configs;
-- DROP TABLE IF EXISTS attribution_logs;
-- DROP TABLE IF EXISTS title_pattern_scores;
-- DROP TABLE IF EXISTS hook_scores;
-- DROP TABLE IF EXISTS structure_scores;
-- DROP TABLE IF EXISTS video_performance_snapshots;
-- DROP TABLE IF EXISTS uploaded_videos;
