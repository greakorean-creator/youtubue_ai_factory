-- Phase 7: Fully Autonomous Selector (Penalty-Aware Selection Engine)
--
-- This migration creates the tables required for Phase 7:
-- - selection_decisions: Audit log for autonomous selection decisions
-- - autonomous_selector_configs: Per-category selector configuration
-- - selector_weight_history: Historical weight tracking for analysis
--
-- IMPORTANT: This system is DISABLED BY DEFAULT.
-- Enable via config: ENABLE_AUTONOMOUS_SELECTOR = True

-- ============================================================================
-- selection_decisions - Audit log for autonomous selection decisions
-- ============================================================================
CREATE TABLE IF NOT EXISTS selection_decisions (
    id SERIAL PRIMARY KEY,
    category VARCHAR(64) NOT NULL,
    entity_type VARCHAR(32) NOT NULL,
    entity_key VARCHAR(256) NOT NULL,

    -- Score components used in decision
    viral_score FLOAT,
    performance_score FLOAT,
    performance_confidence FLOAT,
    penalty_score FLOAT,
    penalty_confidence FLOAT,

    -- Computed weights
    raw_weight FLOAT,
    adjusted_weight FLOAT,
    final_weight FLOAT,

    -- Selection outcome
    was_selected BOOLEAN DEFAULT FALSE,
    selection_rank INTEGER,

    -- Execution context
    execution_mode VARCHAR(32),  -- 'autonomous', 'shadow', 'manual'
    session_id VARCHAR(64),

    -- Guardrails
    guardrails_triggered JSONB,
    weight_adjustments JSONB,

    -- Full explanation (JSON blob for debugging)
    explanation_json JSONB,
    decision_notes JSONB,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_selection_decisions_category ON selection_decisions(category);
CREATE INDEX IF NOT EXISTS ix_selection_decisions_entity ON selection_decisions(entity_type, entity_key);
CREATE INDEX IF NOT EXISTS ix_selection_decisions_session ON selection_decisions(session_id);
CREATE INDEX IF NOT EXISTS ix_selection_decisions_created ON selection_decisions(created_at);
CREATE INDEX IF NOT EXISTS ix_selection_decisions_cat_type ON selection_decisions(category, entity_type);
CREATE INDEX IF NOT EXISTS ix_selection_decisions_selected ON selection_decisions(category, was_selected);


-- ============================================================================
-- autonomous_selector_configs - Per-category selector configuration
-- ============================================================================
CREATE TABLE IF NOT EXISTS autonomous_selector_configs (
    id SERIAL PRIMARY KEY,
    category VARCHAR(64) NOT NULL UNIQUE,

    -- Master switches - DISABLED BY DEFAULT
    enable_autonomous_selector BOOLEAN DEFAULT FALSE,
    shadow_mode BOOLEAN DEFAULT TRUE,
    is_active BOOLEAN DEFAULT TRUE,

    -- Weight blending ratios
    viral_score_base_weight FLOAT DEFAULT 0.3,
    performance_blend_ratio FLOAT DEFAULT 0.5,
    penalty_blend_ratio FLOAT DEFAULT 0.5,

    -- Confidence handling
    min_confidence_for_penalty FLOAT DEFAULT 0.3,
    max_confidence_cap FLOAT DEFAULT 0.9,

    -- Guardrail limits (non-negotiable)
    max_penalty_impact_pct FLOAT DEFAULT 0.15,  -- Max 15% weight reduction from penalty
    min_entity_exposure_pct FLOAT DEFAULT 0.05,  -- Min 5% selection probability
    max_entity_dominance_pct FLOAT DEFAULT 0.40, -- Max 40% for any single entity

    -- Temporal smoothing
    weight_ema_alpha FLOAT DEFAULT 0.2,
    cooldown_threshold FLOAT DEFAULT 0.20,
    cooldown_periods INTEGER DEFAULT 3,

    -- Exploration
    exploration_rate FLOAT DEFAULT 0.10,
    exploration_mode VARCHAR(32) DEFAULT 'softmax_floor',

    -- Requirements
    min_samples_for_autonomous INTEGER DEFAULT 10,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);


-- ============================================================================
-- selector_weight_history - Historical weight tracking for analysis
-- ============================================================================
CREATE TABLE IF NOT EXISTS selector_weight_history (
    id SERIAL PRIMARY KEY,
    category VARCHAR(64) NOT NULL,
    entity_type VARCHAR(32) NOT NULL,
    entity_key VARCHAR(256) NOT NULL,

    -- Weight snapshot
    weight FLOAT NOT NULL,
    viral_component FLOAT,
    performance_component FLOAT,
    penalty_component FLOAT,

    -- Context at time of snapshot
    sample_count INTEGER,
    confidence FLOAT,

    -- Timestamps
    recorded_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_weight_history_entity ON selector_weight_history(category, entity_type, entity_key);
CREATE INDEX IF NOT EXISTS ix_weight_history_recorded ON selector_weight_history(recorded_at);
CREATE INDEX IF NOT EXISTS ix_weight_history_cat_type ON selector_weight_history(category, entity_type);


-- ============================================================================
-- Add confidence column to penalty_scores if not exists (for Phase 7 integration)
-- ============================================================================
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'penalty_scores' AND column_name = 'confidence'
    ) THEN
        ALTER TABLE penalty_scores ADD COLUMN confidence FLOAT DEFAULT 0.0;
    END IF;
END $$;


-- ============================================================================
-- Insert default configurations (can be customized per category)
-- Note: All categories start DISABLED
-- ============================================================================
INSERT INTO autonomous_selector_configs (category, enable_autonomous_selector, shadow_mode)
SELECT c.category, FALSE, TRUE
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
    SELECT 1 FROM autonomous_selector_configs WHERE category = c.category
);

COMMENT ON TABLE selection_decisions IS 'Phase 7: Audit log for every autonomous selection decision';
COMMENT ON TABLE autonomous_selector_configs IS 'Phase 7: Per-category configuration for autonomous selector';
COMMENT ON TABLE selector_weight_history IS 'Phase 7: Historical weight tracking for trend analysis';
