"""
Base Tables - Core database schema

Revision ID: base_001
Create Date: 2024-01-15

This migration creates the base tables that other phases depend on:
- videos: Core video entity
- video_snapshots: Periodic video statistics
- trending_candidates: Viral score evaluations
- analysis_statuses: Analysis progress tracking
- transcripts: Video transcripts
- script_analyses: Script analysis results
- pattern_results: Aggregated patterns
- candidate_contents: Generated content candidates
"""

from alembic import op
import sqlalchemy as sa

# revision identifiers
revision = 'base_001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    """Create base tables."""

    # videos - Core video entity
    op.create_table(
        'videos',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('video_id', sa.String(32), nullable=False),
        sa.Column('title', sa.String(500), nullable=False),
        sa.Column('channel_id', sa.String(64), nullable=True),
        sa.Column('channel_title', sa.String(256), nullable=True),
        sa.Column('category', sa.String(64), nullable=True),
        sa.Column('published_at', sa.DateTime(), nullable=False),
        sa.Column('duration_seconds', sa.Integer(), nullable=True),
        sa.Column('thumbnail_url', sa.String(512), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('video_id'),
    )
    op.create_index('ix_videos_video_id', 'videos', ['video_id'])
    op.create_index('ix_videos_category', 'videos', ['category'])

    # video_snapshots - Periodic statistics
    op.create_table(
        'video_snapshots',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('video_id', sa.String(32), nullable=False),
        sa.Column('view_count', sa.Integer(), default=0, nullable=True),
        sa.Column('like_count', sa.Integer(), default=0, nullable=True),
        sa.Column('comment_count', sa.Integer(), default=0, nullable=True),
        sa.Column('snapshot_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['video_id'], ['videos.video_id']),
    )
    op.create_index('ix_video_snapshots_video_id', 'video_snapshots', ['video_id'])

    # trending_candidates - Viral score evaluations
    op.create_table(
        'trending_candidates',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('video_id', sa.String(32), nullable=False),
        sa.Column('viral_score', sa.Float(), default=0.0, nullable=True),
        sa.Column('growth_speed_score', sa.Float(), default=0.0, nullable=True),
        sa.Column('acceleration_score', sa.Float(), default=0.0, nullable=True),
        sa.Column('engagement_score', sa.Float(), default=0.0, nullable=True),
        sa.Column('retention_score', sa.Float(), default=0.0, nullable=True),
        sa.Column('evaluated_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['video_id'], ['videos.video_id']),
    )
    op.create_index('ix_trending_candidates_video_id', 'trending_candidates', ['video_id'])

    # analysis_statuses - Analysis progress tracking
    op.create_table(
        'analysis_statuses',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('video_id', sa.String(32), nullable=False),
        sa.Column('whisper_status', sa.String(32), default='pending', nullable=True),
        sa.Column('whisper_attempts', sa.Integer(), default=0, nullable=True),
        sa.Column('whisper_error', sa.Text(), nullable=True),
        sa.Column('hook_status', sa.String(32), default='pending', nullable=True),
        sa.Column('hook_attempts', sa.Integer(), default=0, nullable=True),
        sa.Column('hook_error', sa.Text(), nullable=True),
        sa.Column('structure_status', sa.String(32), default='pending', nullable=True),
        sa.Column('structure_attempts', sa.Integer(), default=0, nullable=True),
        sa.Column('structure_error', sa.Text(), nullable=True),
        sa.Column('overall_status', sa.String(32), default='pending', nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('video_id'),
    )
    op.create_index('ix_analysis_statuses_video_id', 'analysis_statuses', ['video_id'])

    # transcripts - Video transcripts
    op.create_table(
        'transcripts',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('video_id', sa.String(32), nullable=False),
        sa.Column('transcript_text', sa.Text(), nullable=False),
        sa.Column('language', sa.String(16), default='en', nullable=True),
        sa.Column('word_count', sa.Integer(), nullable=True),
        sa.Column('duration_seconds', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['video_id'], ['videos.video_id']),
        sa.UniqueConstraint('video_id'),
    )

    # script_analyses - Script analysis results
    op.create_table(
        'script_analyses',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('video_id', sa.String(32), nullable=False),
        sa.Column('hook_text', sa.Text(), nullable=True),
        sa.Column('hook_type', sa.String(64), nullable=True),
        sa.Column('hook_confidence', sa.Float(), nullable=True),
        sa.Column('overall_structure', sa.String(256), nullable=True),
        sa.Column('total_sentences', sa.Integer(), nullable=True),
        sa.Column('avg_sentence_length_seconds', sa.Float(), nullable=True),
        sa.Column('has_cta', sa.Boolean(), default=False, nullable=True),
        sa.Column('full_script', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['video_id'], ['videos.video_id']),
    )
    op.create_index('ix_script_analyses_video_id', 'script_analyses', ['video_id'])
    op.create_index('ix_script_analyses_hook_type', 'script_analyses', ['hook_type'])

    # pattern_results - Aggregated patterns per category
    op.create_table(
        'pattern_results',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('category', sa.String(64), nullable=False),
        sa.Column('analysis_date', sa.Date(), nullable=False),
        sa.Column('top_hook_types', sa.JSON(), nullable=True),
        sa.Column('avg_cut_interval_seconds', sa.Float(), nullable=True),
        sa.Column('subtitle_usage', sa.String(256), nullable=True),
        sa.Column('first_frame_text_frequency', sa.Float(), nullable=True),
        sa.Column('analyzed_video_count', sa.Integer(), default=0, nullable=True),
        sa.Column('raw_data', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('category', 'analysis_date', name='uq_pattern_category_date'),
    )
    op.create_index('ix_pattern_results_category', 'pattern_results', ['category'])

    # candidate_contents - Generated content candidates
    op.create_table(
        'candidate_contents',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('category', sa.String(64), nullable=False),
        sa.Column('structure_template', sa.String(256), nullable=True),
        sa.Column('hook_type', sa.String(64), nullable=True),
        sa.Column('topic', sa.String(256), nullable=True),
        sa.Column('title', sa.String(256), nullable=True),
        sa.Column('hook_text', sa.Text(), nullable=True),
        sa.Column('script', sa.Text(), nullable=True),
        sa.Column('section_count', sa.Integer(), nullable=True),
        sa.Column('has_cta', sa.Boolean(), default=False, nullable=True),
        sa.Column('generation_score', sa.Float(), default=0.0, nullable=True),
        sa.Column('status', sa.String(32), default='draft', nullable=True),
        sa.Column('rejection_reason', sa.Text(), nullable=True),
        sa.Column('content_metadata', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('NOW()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_candidate_contents_category', 'candidate_contents', ['category'])
    op.create_index('ix_candidate_contents_hook_type', 'candidate_contents', ['hook_type'])
    op.create_index('ix_candidate_contents_status', 'candidate_contents', ['status'])


def downgrade():
    """Drop base tables."""
    op.drop_table('candidate_contents')
    op.drop_table('pattern_results')
    op.drop_table('script_analyses')
    op.drop_table('transcripts')
    op.drop_table('analysis_statuses')
    op.drop_table('trending_candidates')
    op.drop_table('video_snapshots')
    op.drop_table('videos')
