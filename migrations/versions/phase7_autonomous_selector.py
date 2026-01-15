"""
Phase 7: Fully Autonomous Selector (Penalty-Aware Selection Engine)

Revision ID: phase7_001
Create Date: 2024-01-15

This migration creates the tables required for Phase 7:
- selection_decisions: Audit log for autonomous selection decisions
- autonomous_selector_configs: Per-category selector configuration
- selector_weight_history: Historical weight tracking for analysis

IMPORTANT: This system is DISABLED BY DEFAULT.
Enable via config: ENABLE_AUTONOMOUS_SELECTOR = True
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers
revision = 'phase7_001'
down_revision = 'phase4_5_001'  # Depends on Phase 4.5
branch_labels = None
depends_on = None


def upgrade():
    """Create Phase 7 tables."""

    # selection_decisions - Audit log for autonomous selection decisions
    op.create_table(
        'selection_decisions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('category', sa.String(64), nullable=False),
        sa.Column('entity_type', sa.String(32), nullable=False),
        sa.Column('entity_key', sa.String(256), nullable=False),

        # Score components used in decision
        sa.Column('viral_score', sa.Float(), nullable=True),
        sa.Column('performance_score', sa.Float(), nullable=True),
        sa.Column('performance_confidence', sa.Float(), nullable=True),
        sa.Column('penalty_score', sa.Float(), nullable=True),
        sa.Column('penalty_confidence', sa.Float(), nullable=True),

        # Computed weights
        sa.Column('raw_weight', sa.Float(), nullable=True),
        sa.Column('adjusted_weight', sa.Float(), nullable=True),
        sa.Column('final_weight', sa.Float(), nullable=True),

        # Selection outcome
        sa.Column('was_selected', sa.Boolean(), default=False, nullable=True),
        sa.Column('selection_rank', sa.Integer(), nullable=True),

        # Execution context
        sa.Column('execution_mode', sa.String(32), nullable=True),  # autonomous, shadow, manual
        sa.Column('session_id', sa.String(64), nullable=True),

        # Guardrails
        sa.Column('guardrails_triggered', sa.JSON(), nullable=True),
        sa.Column('weight_adjustments', sa.JSON(), nullable=True),

        # Full explanation (JSON blob for debugging)
        sa.Column('explanation_json', sa.JSON(), nullable=True),
        sa.Column('decision_notes', sa.JSON(), nullable=True),

        # Timestamps
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),

        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_selection_decisions_category', 'selection_decisions', ['category'])
    op.create_index('ix_selection_decisions_entity', 'selection_decisions', ['entity_type', 'entity_key'])
    op.create_index('ix_selection_decisions_session', 'selection_decisions', ['session_id'])
    op.create_index('ix_selection_decisions_created', 'selection_decisions', ['created_at'])
    op.create_index('ix_selection_decisions_cat_type', 'selection_decisions', ['category', 'entity_type'])
    op.create_index('ix_selection_decisions_selected', 'selection_decisions', ['category', 'was_selected'])

    # autonomous_selector_configs - Per-category selector configuration
    op.create_table(
        'autonomous_selector_configs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('category', sa.String(64), nullable=False),

        # Master switches - DISABLED BY DEFAULT
        sa.Column('enable_autonomous_selector', sa.Boolean(), default=False, nullable=True),
        sa.Column('shadow_mode', sa.Boolean(), default=True, nullable=True),
        sa.Column('is_active', sa.Boolean(), default=True, nullable=True),

        # Weight blending ratios
        sa.Column('viral_score_base_weight', sa.Float(), default=0.3, nullable=True),
        sa.Column('performance_blend_ratio', sa.Float(), default=0.5, nullable=True),
        sa.Column('penalty_blend_ratio', sa.Float(), default=0.5, nullable=True),

        # Confidence handling
        sa.Column('min_confidence_for_penalty', sa.Float(), default=0.3, nullable=True),
        sa.Column('max_confidence_cap', sa.Float(), default=0.9, nullable=True),

        # Guardrail limits (non-negotiable)
        sa.Column('max_penalty_impact_pct', sa.Float(), default=0.15, nullable=True),
        sa.Column('min_entity_exposure_pct', sa.Float(), default=0.05, nullable=True),
        sa.Column('max_entity_dominance_pct', sa.Float(), default=0.40, nullable=True),

        # Temporal smoothing
        sa.Column('weight_ema_alpha', sa.Float(), default=0.2, nullable=True),
        sa.Column('cooldown_threshold', sa.Float(), default=0.20, nullable=True),
        sa.Column('cooldown_periods', sa.Integer(), default=3, nullable=True),

        # Exploration
        sa.Column('exploration_rate', sa.Float(), default=0.10, nullable=True),
        sa.Column('exploration_mode', sa.String(32), default='softmax_floor', nullable=True),

        # Requirements
        sa.Column('min_samples_for_autonomous', sa.Integer(), default=10, nullable=True),

        # Timestamps
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),

        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('category'),
    )

    # selector_weight_history - Historical weight tracking
    op.create_table(
        'selector_weight_history',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('category', sa.String(64), nullable=False),
        sa.Column('entity_type', sa.String(32), nullable=False),
        sa.Column('entity_key', sa.String(256), nullable=False),

        # Weight snapshot
        sa.Column('weight', sa.Float(), nullable=False),
        sa.Column('viral_component', sa.Float(), nullable=True),
        sa.Column('performance_component', sa.Float(), nullable=True),
        sa.Column('penalty_component', sa.Float(), nullable=True),

        # Context at time of snapshot
        sa.Column('sample_count', sa.Integer(), nullable=True),
        sa.Column('confidence', sa.Float(), nullable=True),

        # Timestamps
        sa.Column('recorded_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),

        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_weight_history_entity', 'selector_weight_history', ['category', 'entity_type', 'entity_key'])
    op.create_index('ix_weight_history_recorded', 'selector_weight_history', ['recorded_at'])
    op.create_index('ix_weight_history_cat_type', 'selector_weight_history', ['category', 'entity_type'])


def downgrade():
    """Drop Phase 7 tables."""
    op.drop_table('selector_weight_history')
    op.drop_table('autonomous_selector_configs')
    op.drop_table('selection_decisions')
