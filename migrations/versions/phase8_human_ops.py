"""
Phase 8: Human Ops & Governance Layer

Revision ID: phase8_001
Create Date: 2024-01-15

This migration creates the tables required for Phase 8:
- review_logs: Human review decisions tracking
- governance_configs: System-wide governance configuration
- frozen_patterns: Frozen patterns by operators
- decision_audit_trail: Comprehensive audit trail
- upload_queue: Approved content upload queue
- daily_metrics: Pre-computed dashboard metrics

Phase 8 enables human observation, control, and override of the
autonomous content generation system.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers
revision = 'phase8_001'
down_revision = 'phase7_001'  # Depends on Phase 7
branch_labels = None
depends_on = None


def upgrade():
    """Create Phase 8 tables."""

    # =========================================================================
    # review_logs - Human review decisions
    # =========================================================================
    op.create_table(
        'review_logs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('candidate_content_id', sa.Integer(), nullable=False),

        # Review decision
        sa.Column('action', sa.String(32), nullable=False),  # approved, rejected, edited
        sa.Column('reviewer_id', sa.String(64), nullable=True),

        # Rejection details
        sa.Column('rejection_reason', sa.String(128), nullable=True),
        sa.Column('rejection_notes', sa.Text(), nullable=True),

        # Edit tracking
        sa.Column('fields_edited', sa.JSON(), nullable=True),
        sa.Column('original_values', sa.JSON(), nullable=True),
        sa.Column('edited_values', sa.JSON(), nullable=True),

        # Failure feedback link
        sa.Column('created_failure_event', sa.Boolean(), default=False, nullable=True),
        sa.Column('failure_event_id', sa.Integer(), nullable=True),

        # Metadata
        sa.Column('review_duration_seconds', sa.Integer(), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),

        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['candidate_content_id'], ['candidate_contents.id']),
        sa.ForeignKeyConstraint(['failure_event_id'], ['failure_events.id']),
    )
    op.create_index('ix_review_logs_candidate', 'review_logs', ['candidate_content_id'])
    op.create_index('ix_review_logs_action', 'review_logs', ['action'])
    op.create_index('ix_review_logs_reviewer', 'review_logs', ['reviewer_id', 'reviewed_at'])

    # =========================================================================
    # governance_configs - System governance configuration
    # =========================================================================
    op.create_table(
        'governance_configs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('category', sa.String(64), nullable=False),

        # Master switches (all OFF by default)
        sa.Column('enable_autonomous_selector', sa.Boolean(), default=False, nullable=True),
        sa.Column('enable_performance_learning', sa.Boolean(), default=False, nullable=True),
        sa.Column('enable_failure_feedback', sa.Boolean(), default=False, nullable=True),
        sa.Column('enable_auto_upload', sa.Boolean(), default=False, nullable=True),

        # Rate limits
        sa.Column('max_candidates_per_day', sa.Integer(), default=50, nullable=True),
        sa.Column('max_uploads_per_day', sa.Integer(), default=10, nullable=True),
        sa.Column('max_whisper_retries', sa.Integer(), default=3, nullable=True),
        sa.Column('max_gpt_retries', sa.Integer(), default=3, nullable=True),
        sa.Column('daily_cost_cap_usd', sa.Float(), default=50.0, nullable=True),

        # Exploration/exploitation controls (with guardrail bounds)
        sa.Column('diversity_cap_pct', sa.Float(), default=0.40, nullable=True),
        sa.Column('min_exposure_pct', sa.Float(), default=0.05, nullable=True),
        sa.Column('penalty_impact_cap_pct', sa.Float(), default=0.15, nullable=True),
        sa.Column('exploration_rate', sa.Float(), default=0.10, nullable=True),

        # Safety rules
        sa.Column('min_approved_videos_7d', sa.Integer(), default=50, nullable=True),
        sa.Column('max_error_rate_pct', sa.Float(), default=0.20, nullable=True),
        sa.Column('auto_fallback_to_shadow', sa.Boolean(), default=True, nullable=True),

        # Timestamps
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.Column('updated_by', sa.String(64), nullable=True),

        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('category'),
    )

    # =========================================================================
    # frozen_patterns - Patterns frozen by operators
    # =========================================================================
    op.create_table(
        'frozen_patterns',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('category', sa.String(64), nullable=False),
        sa.Column('entity_type', sa.String(32), nullable=False),
        sa.Column('entity_key', sa.String(256), nullable=False),

        # Freeze status
        sa.Column('is_frozen', sa.Boolean(), default=True, nullable=True),
        sa.Column('freeze_reason', sa.Text(), nullable=True),

        # Operator info
        sa.Column('frozen_by', sa.String(64), nullable=True),
        sa.Column('frozen_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),

        # Unfreeze tracking
        sa.Column('unfrozen_by', sa.String(64), nullable=True),
        sa.Column('unfrozen_at', sa.DateTime(), nullable=True),

        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),

        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('category', 'entity_type', 'entity_key', name='uq_frozen_pattern'),
    )
    op.create_index('ix_frozen_patterns_active', 'frozen_patterns', ['category', 'is_frozen'])

    # =========================================================================
    # decision_audit_trail - Comprehensive audit trail
    # =========================================================================
    op.create_table(
        'decision_audit_trail',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),

        # Decision identification
        sa.Column('decision_type', sa.String(64), nullable=False),
        sa.Column('category', sa.String(64), nullable=True),

        # Reference to related entity
        sa.Column('reference_type', sa.String(64), nullable=True),
        sa.Column('reference_id', sa.Integer(), nullable=True),

        # Decision details
        sa.Column('action', sa.String(64), nullable=False),
        sa.Column('actor_type', sa.String(32), nullable=True),  # system, autonomous, human
        sa.Column('actor_id', sa.String(64), nullable=True),

        # Before/after state
        sa.Column('previous_state', sa.JSON(), nullable=True),
        sa.Column('new_state', sa.JSON(), nullable=True),

        # Reasoning
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('explanation_json', sa.JSON(), nullable=True),

        # Context
        sa.Column('session_id', sa.String(64), nullable=True),
        sa.Column('triggered_by', sa.String(128), nullable=True),

        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),

        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_audit_trail_type_created', 'decision_audit_trail', ['decision_type', 'created_at'])
    op.create_index('ix_audit_trail_category', 'decision_audit_trail', ['category', 'created_at'])
    op.create_index('ix_audit_trail_actor', 'decision_audit_trail', ['actor_type', 'actor_id'])

    # =========================================================================
    # upload_queue - Approved content upload queue
    # =========================================================================
    op.create_table(
        'upload_queue',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('candidate_content_id', sa.Integer(), nullable=False),
        sa.Column('category', sa.String(64), nullable=False),

        # Queue status
        sa.Column('status', sa.String(32), default='pending', nullable=True),
        sa.Column('priority', sa.Integer(), default=0, nullable=True),

        # Scheduling
        sa.Column('scheduled_at', sa.DateTime(), nullable=True),

        # Upload tracking
        sa.Column('upload_attempts', sa.Integer(), default=0, nullable=True),
        sa.Column('last_attempt_at', sa.DateTime(), nullable=True),
        sa.Column('last_error', sa.Text(), nullable=True),

        # Result
        sa.Column('uploaded_video_id', sa.String(32), nullable=True),
        sa.Column('uploaded_at', sa.DateTime(), nullable=True),

        # Approval info
        sa.Column('approved_by', sa.String(64), nullable=True),
        sa.Column('approved_at', sa.DateTime(), nullable=True),

        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),

        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['candidate_content_id'], ['candidate_contents.id']),
        sa.UniqueConstraint('candidate_content_id'),
    )
    op.create_index('ix_upload_queue_status', 'upload_queue', ['status', 'priority'])
    op.create_index('ix_upload_queue_category_status', 'upload_queue', ['category', 'status'])

    # =========================================================================
    # daily_metrics - Pre-computed dashboard metrics
    # =========================================================================
    op.create_table(
        'daily_metrics',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('category', sa.String(64), nullable=False),
        sa.Column('metric_date', sa.Date(), nullable=False),

        # Generation metrics
        sa.Column('candidates_generated', sa.Integer(), default=0, nullable=True),
        sa.Column('candidates_approved', sa.Integer(), default=0, nullable=True),
        sa.Column('candidates_rejected', sa.Integer(), default=0, nullable=True),
        sa.Column('candidates_edited', sa.Integer(), default=0, nullable=True),

        # Upload metrics
        sa.Column('videos_uploaded', sa.Integer(), default=0, nullable=True),
        sa.Column('upload_failures', sa.Integer(), default=0, nullable=True),

        # Performance metrics
        sa.Column('avg_nps_score', sa.Float(), nullable=True),
        sa.Column('avg_retention_3s', sa.Float(), nullable=True),
        sa.Column('avg_watch_ratio', sa.Float(), nullable=True),
        sa.Column('avg_engagement_rate', sa.Float(), nullable=True),

        # Failure metrics
        sa.Column('failure_events_count', sa.Integer(), default=0, nullable=True),
        sa.Column('failure_events_by_type', sa.JSON(), nullable=True),

        # Cost metrics
        sa.Column('whisper_cost_usd', sa.Float(), default=0.0, nullable=True),
        sa.Column('gpt_cost_usd', sa.Float(), default=0.0, nullable=True),
        sa.Column('total_cost_usd', sa.Float(), default=0.0, nullable=True),

        # Diversity metrics
        sa.Column('structure_distribution', sa.JSON(), nullable=True),
        sa.Column('hook_distribution', sa.JSON(), nullable=True),
        sa.Column('dominance_alerts', sa.JSON(), nullable=True),

        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),

        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('category', 'metric_date', name='uq_daily_metrics_cat_date'),
    )
    op.create_index('ix_daily_metrics_date', 'daily_metrics', ['metric_date'])


def downgrade():
    """Drop Phase 8 tables."""
    op.drop_table('daily_metrics')
    op.drop_table('upload_queue')
    op.drop_table('decision_audit_trail')
    op.drop_table('frozen_patterns')
    op.drop_table('governance_configs')
    op.drop_table('review_logs')
