-- Phase 8: Human Ops & Governance Layer
--
-- This migration creates the tables required for Phase 8:
-- - review_logs: Human review decisions tracking
-- - governance_configs: System-wide governance configuration
-- - frozen_patterns: Frozen patterns by operators
-- - decision_audit_trail: Comprehensive audit trail
-- - upload_queue: Approved content upload queue
-- - daily_metrics: Pre-computed dashboard metrics
--
-- Phase 8 enables human observation, control, and override of the
-- autonomous content generation system.

-- ============================================================================
-- review_logs - Human review decisions
-- ============================================================================
CREATE TABLE IF NOT EXISTS review_logs (
    id SERIAL PRIMARY KEY,
    candidate_content_id INTEGER NOT NULL REFERENCES candidate_contents(id),

    -- Review decision
    action VARCHAR(32) NOT NULL,  -- 'approved', 'rejected', 'edited'
    reviewer_id VARCHAR(64),

    -- Rejection details
    rejection_reason VARCHAR(128),
    rejection_notes TEXT,

    -- Edit tracking
    fields_edited JSONB,
    original_values JSONB,
    edited_values JSONB,

    -- Failure feedback link
    created_failure_event BOOLEAN DEFAULT FALSE,
    failure_event_id INTEGER REFERENCES failure_events(id),

    -- Metadata
    review_duration_seconds INTEGER,
    reviewed_at TIMESTAMP DEFAULT NOW(),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_review_logs_candidate ON review_logs(candidate_content_id);
CREATE INDEX IF NOT EXISTS ix_review_logs_action ON review_logs(action);
CREATE INDEX IF NOT EXISTS ix_review_logs_reviewer ON review_logs(reviewer_id, reviewed_at);


-- ============================================================================
-- governance_configs - System governance configuration
-- ============================================================================
CREATE TABLE IF NOT EXISTS governance_configs (
    id SERIAL PRIMARY KEY,
    category VARCHAR(64) NOT NULL UNIQUE,

    -- Master switches (all OFF by default)
    enable_autonomous_selector BOOLEAN DEFAULT FALSE,
    enable_performance_learning BOOLEAN DEFAULT FALSE,
    enable_failure_feedback BOOLEAN DEFAULT FALSE,
    enable_auto_upload BOOLEAN DEFAULT FALSE,

    -- Rate limits
    max_candidates_per_day INTEGER DEFAULT 50,
    max_uploads_per_day INTEGER DEFAULT 10,
    max_whisper_retries INTEGER DEFAULT 3,
    max_gpt_retries INTEGER DEFAULT 3,
    daily_cost_cap_usd FLOAT DEFAULT 50.0,

    -- Exploration/exploitation controls (with guardrail bounds)
    -- diversity_cap: 20-50%, min_exposure: 2-10%
    -- penalty_impact: 5-20%, exploration: 5-25%
    diversity_cap_pct FLOAT DEFAULT 0.40,
    min_exposure_pct FLOAT DEFAULT 0.05,
    penalty_impact_cap_pct FLOAT DEFAULT 0.15,
    exploration_rate FLOAT DEFAULT 0.10,

    -- Safety rules
    min_approved_videos_7d INTEGER DEFAULT 50,
    max_error_rate_pct FLOAT DEFAULT 0.20,
    auto_fallback_to_shadow BOOLEAN DEFAULT TRUE,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    updated_by VARCHAR(64)
);


-- ============================================================================
-- frozen_patterns - Patterns frozen by operators
-- ============================================================================
CREATE TABLE IF NOT EXISTS frozen_patterns (
    id SERIAL PRIMARY KEY,
    category VARCHAR(64) NOT NULL,
    entity_type VARCHAR(32) NOT NULL,  -- 'structure', 'hook', 'title'
    entity_key VARCHAR(256) NOT NULL,

    -- Freeze status
    is_frozen BOOLEAN DEFAULT TRUE,
    freeze_reason TEXT,

    -- Operator info
    frozen_by VARCHAR(64),
    frozen_at TIMESTAMP DEFAULT NOW(),

    -- Unfreeze tracking
    unfrozen_by VARCHAR(64),
    unfrozen_at TIMESTAMP,

    created_at TIMESTAMP DEFAULT NOW(),

    UNIQUE(category, entity_type, entity_key)
);

CREATE INDEX IF NOT EXISTS ix_frozen_patterns_active ON frozen_patterns(category, is_frozen);


-- ============================================================================
-- decision_audit_trail - Comprehensive audit trail
-- ============================================================================
CREATE TABLE IF NOT EXISTS decision_audit_trail (
    id SERIAL PRIMARY KEY,

    -- Decision identification
    decision_type VARCHAR(64) NOT NULL,
    -- Types: 'content_generation', 'autonomous_selection', 'human_review',
    --        'governance_change', 'pattern_freeze', 'auto_fallback'
    category VARCHAR(64),

    -- Reference to related entity
    reference_type VARCHAR(64),
    reference_id INTEGER,

    -- Decision details
    action VARCHAR(64) NOT NULL,
    actor_type VARCHAR(32),  -- 'system', 'autonomous', 'human'
    actor_id VARCHAR(64),

    -- Before/after state
    previous_state JSONB,
    new_state JSONB,

    -- Reasoning
    reason TEXT,
    explanation_json JSONB,

    -- Context
    session_id VARCHAR(64),
    triggered_by VARCHAR(128),

    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_audit_trail_type_created ON decision_audit_trail(decision_type, created_at);
CREATE INDEX IF NOT EXISTS ix_audit_trail_category ON decision_audit_trail(category, created_at);
CREATE INDEX IF NOT EXISTS ix_audit_trail_actor ON decision_audit_trail(actor_type, actor_id);


-- ============================================================================
-- upload_queue - Approved content upload queue
-- ============================================================================
CREATE TABLE IF NOT EXISTS upload_queue (
    id SERIAL PRIMARY KEY,
    candidate_content_id INTEGER NOT NULL UNIQUE REFERENCES candidate_contents(id),
    category VARCHAR(64) NOT NULL,

    -- Queue status
    status VARCHAR(32) DEFAULT 'pending',
    -- Statuses: 'pending', 'processing', 'uploaded', 'failed', 'cancelled'
    priority INTEGER DEFAULT 0,

    -- Scheduling
    scheduled_at TIMESTAMP,

    -- Upload tracking
    upload_attempts INTEGER DEFAULT 0,
    last_attempt_at TIMESTAMP,
    last_error TEXT,

    -- Result
    uploaded_video_id VARCHAR(32),
    uploaded_at TIMESTAMP,

    -- Approval info
    approved_by VARCHAR(64),
    approved_at TIMESTAMP,

    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_upload_queue_status ON upload_queue(status, priority);
CREATE INDEX IF NOT EXISTS ix_upload_queue_category_status ON upload_queue(category, status);


-- ============================================================================
-- daily_metrics - Pre-computed dashboard metrics
-- ============================================================================
CREATE TABLE IF NOT EXISTS daily_metrics (
    id SERIAL PRIMARY KEY,
    category VARCHAR(64) NOT NULL,
    metric_date DATE NOT NULL,

    -- Generation metrics
    candidates_generated INTEGER DEFAULT 0,
    candidates_approved INTEGER DEFAULT 0,
    candidates_rejected INTEGER DEFAULT 0,
    candidates_edited INTEGER DEFAULT 0,

    -- Upload metrics
    videos_uploaded INTEGER DEFAULT 0,
    upload_failures INTEGER DEFAULT 0,

    -- Performance metrics
    avg_nps_score FLOAT,
    avg_retention_3s FLOAT,
    avg_watch_ratio FLOAT,
    avg_engagement_rate FLOAT,

    -- Failure metrics
    failure_events_count INTEGER DEFAULT 0,
    failure_events_by_type JSONB,

    -- Cost metrics
    whisper_cost_usd FLOAT DEFAULT 0.0,
    gpt_cost_usd FLOAT DEFAULT 0.0,
    total_cost_usd FLOAT DEFAULT 0.0,

    -- Diversity metrics
    structure_distribution JSONB,
    hook_distribution JSONB,
    dominance_alerts JSONB,

    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    UNIQUE(category, metric_date)
);

CREATE INDEX IF NOT EXISTS ix_daily_metrics_date ON daily_metrics(metric_date);


-- ============================================================================
-- Insert default governance configurations for common categories
-- ============================================================================
INSERT INTO governance_configs (category)
SELECT c.category
FROM (VALUES
    ('cooking'),
    ('fitness'),
    ('fortune'),
    ('productivity'),
    ('finance'),
    ('tech'),
    ('health'),
    ('education')
) AS c(category)
WHERE NOT EXISTS (
    SELECT 1 FROM governance_configs WHERE category = c.category
);


-- ============================================================================
-- Comments
-- ============================================================================
COMMENT ON TABLE review_logs IS 'Phase 8.2: Human review decisions for content approval/rejection';
COMMENT ON TABLE governance_configs IS 'Phase 8.3: System governance configuration per category';
COMMENT ON TABLE frozen_patterns IS 'Phase 8.3: Patterns frozen by operators (min exposure only)';
COMMENT ON TABLE decision_audit_trail IS 'Phase 8: Comprehensive audit trail for all system decisions';
COMMENT ON TABLE upload_queue IS 'Phase 8.2: Queue of approved content awaiting upload';
COMMENT ON TABLE daily_metrics IS 'Phase 8.1: Pre-computed daily metrics for dashboard';
