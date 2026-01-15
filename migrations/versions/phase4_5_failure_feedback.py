"""
Phase 4.5: Quality & Learning Loop (Failure-Aware Feedback Engine)

Revision ID: phase4_5_001
Create Date: 2024-01-15

This migration creates the tables required for Phase 4.5:
- failure_events: Captured failure signals
- failure_attributions: Maps failures to content entities
- penalty_scores: Accumulated penalty scores
- failure_feedback_configs: Per-category configuration

IMPORTANT: This system is DISABLED BY DEFAULT.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers
revision = 'phase4_5_001'
down_revision = 'phase6_001'  # Depends on Phase 6
branch_labels = None
depends_on = None


def upgrade():
    """Create Phase 4.5 tables."""

    # failure_events - Captured failure signals
    op.create_table(
        'failure_events',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('video_id', sa.String(32), nullable=False),
        sa.Column('category', sa.String(64), nullable=False),
        sa.Column('failure_type', sa.String(64), nullable=False),
        sa.Column('failure_subtype', sa.String(64), nullable=True),
        sa.Column('severity', sa.Float(), nullable=False),
        sa.Column('confidence', sa.Float(), default=1.0, nullable=True),
        sa.Column('detected_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.Column('hours_since_upload', sa.Integer(), nullable=True),
        sa.Column('metrics_snapshot', sa.JSON(), nullable=True),
        sa.Column('explanation', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_failure_events_video', 'failure_events', ['video_id'])
    op.create_index('ix_failure_events_category', 'failure_events', ['category'])
    op.create_index('ix_failure_events_type', 'failure_events', ['failure_type'])
    op.create_index('ix_failure_events_video_type', 'failure_events', ['video_id', 'failure_type'])
    op.create_index('ix_failure_events_category_type', 'failure_events', ['category', 'failure_type'])

    # failure_attributions - Maps failures to content entities
    op.create_table(
        'failure_attributions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('failure_event_id', sa.Integer(), nullable=False),
        sa.Column('video_id', sa.String(32), nullable=False),
        sa.Column('category', sa.String(64), nullable=False),
        sa.Column('structure_template', sa.String(256), nullable=True),
        sa.Column('structure_blame', sa.Float(), default=0.0, nullable=True),
        sa.Column('hook_type', sa.String(64), nullable=True),
        sa.Column('hook_blame', sa.Float(), default=0.0, nullable=True),
        sa.Column('title_pattern', sa.String(256), nullable=True),
        sa.Column('title_blame', sa.Float(), default=0.0, nullable=True),
        sa.Column('structure_penalty', sa.Float(), default=0.0, nullable=True),
        sa.Column('hook_penalty', sa.Float(), default=0.0, nullable=True),
        sa.Column('title_penalty', sa.Float(), default=0.0, nullable=True),
        sa.Column('confidence', sa.Float(), default=1.0, nullable=True),
        sa.Column('attribution_reason', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['failure_event_id'], ['failure_events.id']),
    )
    op.create_index('ix_failure_attr_event', 'failure_attributions', ['failure_event_id'])
    op.create_index('ix_failure_attr_video', 'failure_attributions', ['video_id'])

    # penalty_scores - Accumulated penalty scores
    op.create_table(
        'penalty_scores',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('category', sa.String(64), nullable=False),
        sa.Column('entity_type', sa.String(32), nullable=False),
        sa.Column('entity_key', sa.String(256), nullable=False),
        sa.Column('penalty_score', sa.Float(), default=0.0, nullable=True),
        sa.Column('ema_penalty', sa.Float(), default=0.0, nullable=True),
        sa.Column('sample_count', sa.Integer(), default=0, nullable=True),
        sa.Column('failure_type_counts', sa.JSON(), nullable=True),
        sa.Column('last_updated', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.Column('last_failure_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('category', 'entity_type', 'entity_key', name='uq_penalty_cat_type_key'),
    )
    op.create_index('ix_penalty_scores_category', 'penalty_scores', ['category'])
    op.create_index('ix_penalty_scores_cat_type', 'penalty_scores', ['category', 'entity_type'])
    op.create_index('ix_penalty_scores_penalty', 'penalty_scores', ['category', 'penalty_score'])

    # failure_feedback_configs - Per-category configuration
    op.create_table(
        'failure_feedback_configs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('category', sa.String(64), nullable=False),

        # Master switch - DISABLED BY DEFAULT
        sa.Column('enable_failure_feedback', sa.Boolean(), default=False, nullable=True),

        # Detection thresholds
        sa.Column('ctr_failure_threshold', sa.Float(), default=0.02, nullable=True),
        sa.Column('retention_3s_failure_threshold', sa.Float(), default=0.30, nullable=True),
        sa.Column('watch_ratio_failure_threshold', sa.Float(), default=0.20, nullable=True),
        sa.Column('velocity_stall_threshold', sa.Float(), default=0.5, nullable=True),

        # Attribution weights
        sa.Column('blame_structure_default', sa.Float(), default=0.40, nullable=True),
        sa.Column('blame_hook_default', sa.Float(), default=0.40, nullable=True),
        sa.Column('blame_title_default', sa.Float(), default=0.20, nullable=True),

        # Penalty accumulation
        sa.Column('min_failure_samples', sa.Integer(), default=5, nullable=True),
        sa.Column('max_penalty_per_update', sa.Float(), default=0.05, nullable=True),
        sa.Column('penalty_ema_alpha', sa.Float(), default=0.1, nullable=True),

        # Pattern fatigue detection
        sa.Column('hook_overuse_threshold', sa.Integer(), default=10, nullable=True),
        sa.Column('title_pattern_fatigue_threshold', sa.Integer(), default=5, nullable=True),

        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('category'),
    )


def downgrade():
    """Drop Phase 4.5 tables."""
    op.drop_table('failure_feedback_configs')
    op.drop_table('penalty_scores')
    op.drop_table('failure_attributions')
    op.drop_table('failure_events')
