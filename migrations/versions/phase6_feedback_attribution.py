"""
Phase 6: Performance Feedback & Attribution Engine

Revision ID: phase6_001
Create Date: 2024-01-15

This migration creates the tables required for Phase 6:
- uploaded_videos: Links generated content to uploaded YouTube videos
- video_performance_snapshots: Periodic performance metrics
- structure_scores: Performance-weighted structure template scores
- hook_scores: Performance-weighted hook type scores
- title_pattern_scores: Performance-weighted title pattern scores
- attribution_logs: Audit trail for attribution calculations
- feedback_configs: Per-category configuration
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers
revision = 'phase6_001'
down_revision = 'base_001'  # Depends on base tables
branch_labels = None
depends_on = None


def upgrade():
    """Create Phase 6 tables."""

    # uploaded_videos - Links generated content to uploaded YouTube videos
    op.create_table(
        'uploaded_videos',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('candidate_content_id', sa.Integer(), nullable=False),
        sa.Column('youtube_video_id', sa.String(32), nullable=False),
        sa.Column('uploaded_at', sa.DateTime(), nullable=False),
        sa.Column('channel_id', sa.String(64), nullable=True),
        sa.Column('structure_template', sa.String(256), nullable=True),
        sa.Column('hook_type', sa.String(64), nullable=True),
        sa.Column('title_pattern', sa.String(256), nullable=True),
        sa.Column('category', sa.String(64), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['candidate_content_id'], ['candidate_contents.id']),
        sa.UniqueConstraint('youtube_video_id'),
    )
    op.create_index('ix_uploaded_videos_candidate', 'uploaded_videos', ['candidate_content_id'])
    op.create_index('ix_uploaded_videos_youtube', 'uploaded_videos', ['youtube_video_id'])
    op.create_index('ix_uploaded_videos_category_uploaded', 'uploaded_videos', ['category', 'uploaded_at'])

    # video_performance_snapshots - Periodic performance metrics
    op.create_table(
        'video_performance_snapshots',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('video_id', sa.String(32), nullable=False),
        sa.Column('hours_since_upload', sa.Integer(), nullable=False),
        sa.Column('views', sa.Integer(), default=0, nullable=True),
        sa.Column('retention_3s', sa.Float(), nullable=True),
        sa.Column('avg_watch_ratio', sa.Float(), nullable=True),
        sa.Column('engagement_rate', sa.Float(), nullable=True),
        sa.Column('likes', sa.Integer(), default=0, nullable=True),
        sa.Column('comments', sa.Integer(), default=0, nullable=True),
        sa.Column('shares', sa.Integer(), default=0, nullable=True),
        sa.Column('view_velocity', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('video_id', 'hours_since_upload', name='uq_perf_video_hours'),
    )
    op.create_index('ix_perf_snapshot_video', 'video_performance_snapshots', ['video_id'])
    op.create_index('ix_perf_snapshot_video_hours', 'video_performance_snapshots', ['video_id', 'hours_since_upload'])

    # structure_scores - Performance-weighted structure template scores
    op.create_table(
        'structure_scores',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('category', sa.String(64), nullable=False),
        sa.Column('structure_template', sa.String(256), nullable=False),
        sa.Column('score', sa.Float(), default=50.0, nullable=True),
        sa.Column('confidence', sa.Float(), default=0.0, nullable=True),
        sa.Column('sample_count', sa.Integer(), default=0, nullable=True),
        sa.Column('cumulative_credit', sa.Float(), default=0.0, nullable=True),
        sa.Column('ema_score', sa.Float(), default=50.0, nullable=True),
        sa.Column('last_updated', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.Column('decay_applied_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('category', 'structure_template', name='uq_struct_cat_template'),
    )
    op.create_index('ix_structure_scores_category', 'structure_scores', ['category'])
    op.create_index('ix_structure_scores_cat_score', 'structure_scores', ['category', 'score'])

    # hook_scores - Performance-weighted hook type scores
    op.create_table(
        'hook_scores',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('category', sa.String(64), nullable=False),
        sa.Column('hook_type', sa.String(64), nullable=False),
        sa.Column('score', sa.Float(), default=50.0, nullable=True),
        sa.Column('confidence', sa.Float(), default=0.0, nullable=True),
        sa.Column('sample_count', sa.Integer(), default=0, nullable=True),
        sa.Column('cumulative_credit', sa.Float(), default=0.0, nullable=True),
        sa.Column('ema_score', sa.Float(), default=50.0, nullable=True),
        sa.Column('last_updated', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.Column('decay_applied_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('category', 'hook_type', name='uq_hook_cat_type'),
    )
    op.create_index('ix_hook_scores_category', 'hook_scores', ['category'])
    op.create_index('ix_hook_scores_cat_score', 'hook_scores', ['category', 'score'])

    # title_pattern_scores - Performance-weighted title pattern scores
    op.create_table(
        'title_pattern_scores',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('category', sa.String(64), nullable=False),
        sa.Column('pattern_signature', sa.String(256), nullable=False),
        sa.Column('score', sa.Float(), default=50.0, nullable=True),
        sa.Column('confidence', sa.Float(), default=0.0, nullable=True),
        sa.Column('sample_count', sa.Integer(), default=0, nullable=True),
        sa.Column('cumulative_credit', sa.Float(), default=0.0, nullable=True),
        sa.Column('ema_score', sa.Float(), default=50.0, nullable=True),
        sa.Column('example_titles', sa.JSON(), nullable=True),
        sa.Column('last_updated', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.Column('decay_applied_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('category', 'pattern_signature', name='uq_title_cat_pattern'),
    )
    op.create_index('ix_title_pattern_scores_category', 'title_pattern_scores', ['category'])
    op.create_index('ix_title_pattern_scores_cat_score', 'title_pattern_scores', ['category', 'score'])

    # attribution_logs - Audit trail for attribution calculations
    op.create_table(
        'attribution_logs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('video_id', sa.String(32), nullable=False),
        sa.Column('category', sa.String(64), nullable=False),
        sa.Column('nps_score', sa.Float(), nullable=True),
        sa.Column('hours_since_upload', sa.Integer(), nullable=True),
        sa.Column('structure_template', sa.String(256), nullable=True),
        sa.Column('structure_credit', sa.Float(), nullable=True),
        sa.Column('hook_type', sa.String(64), nullable=True),
        sa.Column('hook_credit', sa.Float(), nullable=True),
        sa.Column('title_pattern', sa.String(256), nullable=True),
        sa.Column('title_credit', sa.Float(), nullable=True),
        sa.Column('is_outlier', sa.Boolean(), default=False, nullable=True),
        sa.Column('outlier_reason', sa.String(256), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_attribution_log_video', 'attribution_logs', ['video_id'])
    op.create_index('ix_attribution_log_video_created', 'attribution_logs', ['video_id', 'created_at'])

    # feedback_configs - Per-category configuration
    op.create_table(
        'feedback_configs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('category', sa.String(64), nullable=False),
        sa.Column('weight_retention_3s', sa.Float(), default=0.30, nullable=True),
        sa.Column('weight_avg_watch_ratio', sa.Float(), default=0.30, nullable=True),
        sa.Column('weight_engagement_rate', sa.Float(), default=0.20, nullable=True),
        sa.Column('weight_view_acceleration', sa.Float(), default=0.20, nullable=True),
        sa.Column('attribution_structure', sa.Float(), default=0.40, nullable=True),
        sa.Column('attribution_hook', sa.Float(), default=0.40, nullable=True),
        sa.Column('attribution_title', sa.Float(), default=0.20, nullable=True),
        sa.Column('ema_alpha', sa.Float(), default=0.1, nullable=True),
        sa.Column('min_samples_for_confidence', sa.Integer(), default=5, nullable=True),
        sa.Column('decay_days', sa.Integer(), default=30, nullable=True),
        sa.Column('outlier_std_threshold', sa.Float(), default=3.0, nullable=True),
        sa.Column('max_score_change_per_cycle', sa.Float(), default=10.0, nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('category'),
    )


def downgrade():
    """Drop Phase 6 tables."""
    op.drop_table('feedback_configs')
    op.drop_table('attribution_logs')
    op.drop_table('title_pattern_scores')
    op.drop_table('hook_scores')
    op.drop_table('structure_scores')
    op.drop_table('video_performance_snapshots')
    op.drop_table('uploaded_videos')
