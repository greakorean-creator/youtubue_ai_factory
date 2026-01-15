"""
Database models for YouTube AI Factory.

Includes existing models and Phase 6 feedback attribution models.
"""

from datetime import datetime, date
from typing import Optional, List, Dict, Any

from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    Boolean,
    DateTime,
    Date,
    Text,
    ForeignKey,
    JSON,
    UniqueConstraint,
    Index,
)
from sqlalchemy.orm import relationship

from src.database.connection import Base


# =============================================================================
# Core Video Models
# =============================================================================


class Video(Base):
    """Core video entity."""

    __tablename__ = "videos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    video_id = Column(String(32), unique=True, nullable=False, index=True)
    title = Column(String(500), nullable=False)
    channel_id = Column(String(64))
    channel_title = Column(String(256))
    category = Column(String(64), index=True)
    published_at = Column(DateTime, nullable=False)
    duration_seconds = Column(Integer)
    thumbnail_url = Column(String(512))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    trending_candidates = relationship("TrendingCandidate", back_populates="video")
    script_analyses = relationship("ScriptAnalysis", back_populates="video")
    transcripts = relationship("Transcript", back_populates="video")


class VideoSnapshot(Base):
    """Periodic snapshot of video statistics."""

    __tablename__ = "video_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    video_id = Column(String(32), ForeignKey("videos.video_id"), nullable=False, index=True)
    view_count = Column(Integer, default=0)
    like_count = Column(Integer, default=0)
    comment_count = Column(Integer, default=0)
    snapshot_at = Column(DateTime, default=datetime.utcnow)


# =============================================================================
# Scoring & Analysis Models
# =============================================================================


class TrendingCandidate(Base):
    """Viral score evaluation result."""

    __tablename__ = "trending_candidates"

    id = Column(Integer, primary_key=True, autoincrement=True)
    video_id = Column(String(32), ForeignKey("videos.video_id"), nullable=False, index=True)
    viral_score = Column(Float, default=0.0)
    growth_speed_score = Column(Float, default=0.0)
    acceleration_score = Column(Float, default=0.0)
    engagement_score = Column(Float, default=0.0)
    retention_score = Column(Float, default=0.0)
    evaluated_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    video = relationship("Video", back_populates="trending_candidates")


class AnalysisStatus(Base):
    """Tracks analysis progress per video."""

    __tablename__ = "analysis_statuses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    video_id = Column(String(32), unique=True, nullable=False, index=True)

    # Whisper transcription status
    whisper_status = Column(String(32), default="pending")
    whisper_attempts = Column(Integer, default=0)
    whisper_error = Column(Text)

    # Hook analysis status
    hook_status = Column(String(32), default="pending")
    hook_attempts = Column(Integer, default=0)
    hook_error = Column(Text)

    # Structure analysis status
    structure_status = Column(String(32), default="pending")
    structure_attempts = Column(Integer, default=0)
    structure_error = Column(Text)

    # Overall status
    overall_status = Column(String(32), default="pending")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Transcript(Base):
    """Video transcript from Whisper."""

    __tablename__ = "transcripts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    video_id = Column(String(32), ForeignKey("videos.video_id"), nullable=False, unique=True)
    transcript_text = Column(Text, nullable=False)
    language = Column(String(16), default="en")
    word_count = Column(Integer)
    duration_seconds = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    video = relationship("Video", back_populates="transcripts")


class ScriptAnalysis(Base):
    """Analysis results for video scripts."""

    __tablename__ = "script_analyses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    video_id = Column(String(32), ForeignKey("videos.video_id"), nullable=False, index=True)

    # Hook analysis
    hook_text = Column(Text)
    hook_type = Column(String(64), index=True)
    hook_confidence = Column(Float)

    # Structure analysis
    overall_structure = Column(String(256))
    total_sentences = Column(Integer)
    avg_sentence_length_seconds = Column(Float)
    has_cta = Column(Boolean, default=False)

    # Full script
    full_script = Column(Text)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    video = relationship("Video", back_populates="script_analyses")


class PatternResult(Base):
    """Aggregated pattern analysis per category."""

    __tablename__ = "pattern_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(64), nullable=False, index=True)
    analysis_date = Column(Date, nullable=False)

    # Aggregated patterns
    top_hook_types = Column(JSON)
    avg_cut_interval_seconds = Column(Float)
    subtitle_usage = Column(String(256))
    first_frame_text_frequency = Column(Float)

    # Metadata
    analyzed_video_count = Column(Integer, default=0)
    raw_data = Column(JSON)

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("category", "analysis_date", name="uq_pattern_category_date"),
    )


# =============================================================================
# Generation Models
# =============================================================================


class CandidateContent(Base):
    """Generated content candidates."""

    __tablename__ = "candidate_contents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(64), nullable=False, index=True)

    # Generation inputs
    structure_template = Column(String(256))
    hook_type = Column(String(64), index=True)
    topic = Column(String(256))

    # Generated content
    title = Column(String(256))
    hook_text = Column(Text)
    script = Column(Text)
    section_count = Column(Integer)
    has_cta = Column(Boolean, default=False)

    # Scoring
    generation_score = Column(Float, default=0.0)

    # Workflow status
    status = Column(String(32), default="draft", index=True)
    rejection_reason = Column(Text)

    # Metadata (named content_metadata to avoid SQLAlchemy reserved name)
    content_metadata = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# =============================================================================
# Phase 6: Performance Feedback & Attribution Models
# =============================================================================


class UploadedVideo(Base):
    """
    Links generated candidate content to uploaded YouTube videos.
    Required for attribution feedback loop.
    """

    __tablename__ = "uploaded_videos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    candidate_content_id = Column(Integer, ForeignKey("candidate_contents.id"), nullable=False, index=True)
    youtube_video_id = Column(String(32), unique=True, nullable=False, index=True)

    # Upload metadata
    uploaded_at = Column(DateTime, nullable=False)
    channel_id = Column(String(64))

    # Snapshot of generation metadata at upload time
    structure_template = Column(String(256))
    hook_type = Column(String(64))
    title_pattern = Column(String(256))
    category = Column(String(64), index=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_uploaded_videos_category_uploaded", "category", "uploaded_at"),
    )


class VideoPerformanceSnapshot(Base):
    """
    Periodic performance snapshots for uploaded videos.
    Collected at 24h, 48h, 72h intervals.
    """

    __tablename__ = "video_performance_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    video_id = Column(String(32), nullable=False, index=True)
    hours_since_upload = Column(Integer, nullable=False)

    # Core metrics
    views = Column(Integer, default=0)
    retention_3s = Column(Float)  # % retained after 3 seconds
    avg_watch_ratio = Column(Float)  # average view duration / video duration
    engagement_rate = Column(Float)  # (likes + comments) / views

    # Additional metrics
    likes = Column(Integer, default=0)
    comments = Column(Integer, default=0)
    shares = Column(Integer, default=0)
    view_velocity = Column(Float)  # views per hour at snapshot time

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("video_id", "hours_since_upload", name="uq_perf_video_hours"),
        Index("ix_perf_snapshot_video_hours", "video_id", "hours_since_upload"),
    )


class StructureScore(Base):
    """
    Performance-weighted scores for structure templates.
    Updated via attribution engine based on real upload performance.
    """

    __tablename__ = "structure_scores"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(64), nullable=False, index=True)
    structure_template = Column(String(256), nullable=False)

    # Score metrics
    score = Column(Float, default=50.0)  # 0-100 scale
    confidence = Column(Float, default=0.0)  # 0-1 confidence level
    sample_count = Column(Integer, default=0)

    # EMA tracking
    cumulative_credit = Column(Float, default=0.0)
    ema_score = Column(Float, default=50.0)

    # Staleness tracking
    last_updated = Column(DateTime, default=datetime.utcnow)
    decay_applied_at = Column(DateTime)

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("category", "structure_template", name="uq_struct_cat_template"),
        Index("ix_structure_scores_cat_score", "category", "score"),
    )


class HookScore(Base):
    """
    Performance-weighted scores for hook types.
    Updated via attribution engine based on real upload performance.
    """

    __tablename__ = "hook_scores"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(64), nullable=False, index=True)
    hook_type = Column(String(64), nullable=False)

    # Score metrics
    score = Column(Float, default=50.0)  # 0-100 scale
    confidence = Column(Float, default=0.0)  # 0-1 confidence level
    sample_count = Column(Integer, default=0)

    # EMA tracking
    cumulative_credit = Column(Float, default=0.0)
    ema_score = Column(Float, default=50.0)

    # Staleness tracking
    last_updated = Column(DateTime, default=datetime.utcnow)
    decay_applied_at = Column(DateTime)

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("category", "hook_type", name="uq_hook_cat_type"),
        Index("ix_hook_scores_cat_score", "category", "score"),
    )


class TitlePatternScore(Base):
    """
    Performance-weighted scores for title patterns.
    Pattern signatures are derived from title characteristics.
    Updated via attribution engine based on real upload performance.
    """

    __tablename__ = "title_pattern_scores"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(64), nullable=False, index=True)
    pattern_signature = Column(String(256), nullable=False)

    # Score metrics
    score = Column(Float, default=50.0)  # 0-100 scale
    confidence = Column(Float, default=0.0)  # 0-1 confidence level
    sample_count = Column(Integer, default=0)

    # EMA tracking
    cumulative_credit = Column(Float, default=0.0)
    ema_score = Column(Float, default=50.0)

    # Example titles with this pattern
    example_titles = Column(JSON)

    # Staleness tracking
    last_updated = Column(DateTime, default=datetime.utcnow)
    decay_applied_at = Column(DateTime)

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("category", "pattern_signature", name="uq_title_cat_pattern"),
        Index("ix_title_pattern_scores_cat_score", "category", "score"),
    )


class AttributionLog(Base):
    """
    Audit log for attribution calculations.
    Tracks how credits were assigned for each video.
    """

    __tablename__ = "attribution_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    video_id = Column(String(32), nullable=False, index=True)
    category = Column(String(64), nullable=False)

    # Input metrics
    nps_score = Column(Float)  # Normalized Performance Score
    hours_since_upload = Column(Integer)

    # Attribution breakdown
    structure_template = Column(String(256))
    structure_credit = Column(Float)
    hook_type = Column(String(64))
    hook_credit = Column(Float)
    title_pattern = Column(String(256))
    title_credit = Column(Float)

    # Flags
    is_outlier = Column(Boolean, default=False)
    outlier_reason = Column(String(256))

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_attribution_log_video_created", "video_id", "created_at"),
    )


class FeedbackConfig(Base):
    """
    Per-category configuration for NPS weights and attribution splits.
    """

    __tablename__ = "feedback_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(64), unique=True, nullable=False)

    # NPS weights (should sum to 1.0)
    weight_retention_3s = Column(Float, default=0.30)
    weight_avg_watch_ratio = Column(Float, default=0.30)
    weight_engagement_rate = Column(Float, default=0.20)
    weight_view_acceleration = Column(Float, default=0.20)

    # Attribution splits (should sum to 1.0)
    attribution_structure = Column(Float, default=0.40)
    attribution_hook = Column(Float, default=0.40)
    attribution_title = Column(Float, default=0.20)

    # EMA config
    ema_alpha = Column(Float, default=0.1)  # Learning rate for EMA
    min_samples_for_confidence = Column(Integer, default=5)
    decay_days = Column(Integer, default=30)  # Days before staleness decay kicks in

    # Outlier detection
    outlier_std_threshold = Column(Float, default=3.0)  # Standard deviations for outlier
    max_score_change_per_cycle = Column(Float, default=10.0)  # Cap score changes

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# =============================================================================
# Phase 4.5: Quality & Learning Loop (Failure-Aware Feedback Engine)
# =============================================================================


class FailureEvent(Base):
    """
    Captured failure signals from video performance.

    Phase 4.5: Read-only failure detection - does not affect generation.
    Failures are explicit, typed, and attributable.
    """

    __tablename__ = "failure_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    video_id = Column(String(32), nullable=False, index=True)
    category = Column(String(64), nullable=False, index=True)

    # Failure classification
    failure_type = Column(String(64), nullable=False, index=True)
    failure_subtype = Column(String(64))  # More specific classification

    # Severity and confidence
    severity = Column(Float, nullable=False)  # 0-1 scale
    confidence = Column(Float, default=1.0)  # Confidence in detection

    # Context
    detected_at = Column(DateTime, default=datetime.utcnow)
    hours_since_upload = Column(Integer)

    # Metrics snapshot at time of failure
    metrics_snapshot = Column(JSON)  # Raw metrics for explainability

    # Human-readable explanation
    explanation = Column(Text)

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_failure_events_video_type", "video_id", "failure_type"),
        Index("ix_failure_events_category_type", "category", "failure_type"),
    )


class FailureAttribution(Base):
    """
    Maps failure events to content entities (structure/hook/title).

    Phase 4.5: Supports partial attribution - entities share blame
    proportionally rather than 100% to one entity.
    """

    __tablename__ = "failure_attributions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    failure_event_id = Column(Integer, ForeignKey("failure_events.id"), nullable=False, index=True)
    video_id = Column(String(32), nullable=False, index=True)
    category = Column(String(64), nullable=False)

    # Entity attribution
    structure_template = Column(String(256))
    structure_blame = Column(Float, default=0.0)  # 0-1 proportion of blame

    hook_type = Column(String(64))
    hook_blame = Column(Float, default=0.0)  # 0-1 proportion of blame

    title_pattern = Column(String(256))
    title_blame = Column(Float, default=0.0)  # 0-1 proportion of blame

    # Computed penalty (severity * blame)
    structure_penalty = Column(Float, default=0.0)
    hook_penalty = Column(Float, default=0.0)
    title_penalty = Column(Float, default=0.0)

    # Attribution confidence
    confidence = Column(Float, default=1.0)

    # Explanation
    attribution_reason = Column(Text)

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_failure_attr_video", "video_id"),
    )


class PenaltyScore(Base):
    """
    Accumulated penalty scores for content entities.

    Phase 4.5: Read-only to generation - these scores are observed
    but do NOT influence selector weights or generation decisions.
    """

    __tablename__ = "penalty_scores"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(64), nullable=False, index=True)

    # Entity identification
    entity_type = Column(String(32), nullable=False)  # "structure", "hook", or "title"
    entity_key = Column(String(256), nullable=False)  # Template/type/pattern

    # Penalty metrics
    penalty_score = Column(Float, default=0.0)  # Accumulated penalty (higher = worse)
    ema_penalty = Column(Float, default=0.0)  # EMA-smoothed penalty
    sample_count = Column(Integer, default=0)

    # Failure type breakdown
    failure_type_counts = Column(JSON)  # {failure_type: count}

    # Staleness
    last_updated = Column(DateTime, default=datetime.utcnow)
    last_failure_at = Column(DateTime)

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("category", "entity_type", "entity_key", name="uq_penalty_cat_type_key"),
        Index("ix_penalty_scores_cat_type", "category", "entity_type"),
        Index("ix_penalty_scores_penalty", "category", "penalty_score"),
    )


class FailureFeedbackConfig(Base):
    """
    Configuration for Phase 4.5 failure feedback system.

    IMPORTANT: enable_failure_feedback defaults to False.
    This system is dormant by default and must be explicitly enabled.
    """

    __tablename__ = "failure_feedback_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(64), unique=True, nullable=False)

    # Master switch - DISABLED BY DEFAULT
    enable_failure_feedback = Column(Boolean, default=False)

    # Detection thresholds
    ctr_failure_threshold = Column(Float, default=0.02)  # Below 2% CTR = failure
    retention_3s_failure_threshold = Column(Float, default=0.30)  # Below 30% = failure
    watch_ratio_failure_threshold = Column(Float, default=0.20)  # Below 20% = failure
    velocity_stall_threshold = Column(Float, default=0.5)  # 50% velocity drop = stall

    # Attribution weights for failure types
    blame_structure_default = Column(Float, default=0.40)
    blame_hook_default = Column(Float, default=0.40)
    blame_title_default = Column(Float, default=0.20)

    # Penalty accumulation
    min_failure_samples = Column(Integer, default=5)
    max_penalty_per_update = Column(Float, default=0.05)
    penalty_ema_alpha = Column(Float, default=0.1)

    # Pattern fatigue detection
    hook_overuse_threshold = Column(Integer, default=10)  # Uses in 7 days
    title_pattern_fatigue_threshold = Column(Integer, default=5)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# =============================================================================
# Phase 7: Fully Autonomous Selector (Penalty-Aware Selection Engine)
# =============================================================================


class SelectionDecision(Base):
    """
    Audit log for autonomous selection decisions.

    Phase 7: Every selection decision is logged with full explainability.
    This enables human review and debugging of autonomous behavior.
    """

    __tablename__ = "selection_decisions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(64), nullable=False, index=True)
    entity_type = Column(String(32), nullable=False)  # "structure", "hook", or "title"
    entity_key = Column(String(256), nullable=False)

    # Score components
    viral_score = Column(Float)
    performance_score = Column(Float)
    performance_confidence = Column(Float)
    penalty_score = Column(Float)
    penalty_confidence = Column(Float)

    # Computed weights
    raw_weight = Column(Float)
    adjusted_weight = Column(Float)
    final_weight = Column(Float)

    # Selection outcome
    was_selected = Column(Boolean, default=False)
    selection_rank = Column(Integer)

    # Execution mode
    execution_mode = Column(String(32), default="autonomous")  # "autonomous", "shadow", "manual"
    session_id = Column(String(64), index=True)  # Groups decisions from same run

    # Guardrails
    guardrails_triggered = Column(JSON)  # List of guardrail violations
    weight_adjustments = Column(JSON)  # Adjustments made

    # Explanation
    explanation_json = Column(JSON)  # Full explanation blob
    decision_notes = Column(JSON)  # List of explanation strings

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_selection_decision_cat_type", "category", "entity_type"),
        Index("ix_selection_decision_session", "session_id"),
    )


class AutonomousSelectorConfig(Base):
    """
    Configuration for Phase 7 autonomous selector.

    IMPORTANT: enable_autonomous_selector defaults to False.
    Phase 7 must support gradual rollout and safe rollback.
    """

    __tablename__ = "autonomous_selector_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(64), unique=True, nullable=False)

    # Master switch - DISABLED BY DEFAULT
    enable_autonomous_selector = Column(Boolean, default=False)

    # Shadow mode - compute but don't apply
    shadow_mode = Column(Boolean, default=True)

    # Weight blending
    penalty_blend_ratio = Column(Float, default=0.5)  # 0-1, how much penalty influences
    performance_blend_ratio = Column(Float, default=0.5)  # 0-1, how much performance influences
    viral_score_base_weight = Column(Float, default=0.3)  # Base weight for viral scores

    # Guardrails - MANDATORY
    max_penalty_impact_pct = Column(Float, default=0.15)  # Max 15% weight reduction from penalty
    min_entity_exposure_pct = Column(Float, default=0.05)  # Min 5% selection probability
    max_entity_dominance_pct = Column(Float, default=0.40)  # Max 40% for any single entity

    # Confidence thresholds
    min_confidence_for_penalty = Column(Float, default=0.3)  # Min confidence to apply penalty
    max_confidence_cap = Column(Float, default=0.9)  # Cap confidence to prevent overconfidence

    # Stability controls
    weight_ema_alpha = Column(Float, default=0.2)  # EMA for weight smoothing
    cooldown_threshold = Column(Float, default=0.20)  # Weight shift requiring cooldown
    cooldown_periods = Column(Integer, default=3)  # Periods to spread large shifts

    # Exploration (diversity protection)
    exploration_rate = Column(Float, default=0.10)  # 10% random exploration
    exploration_mode = Column(String(32), default="softmax_floor")  # "epsilon_greedy" or "softmax_floor"

    # Sample requirements
    min_samples_for_autonomous = Column(Integer, default=10)  # Min samples before autonomous

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class SelectorWeightHistory(Base):
    """
    Historical record of selector weights for stability analysis.

    Phase 7: Used to detect oscillation and apply temporal smoothing.
    """

    __tablename__ = "selector_weight_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(64), nullable=False, index=True)
    entity_type = Column(String(32), nullable=False)
    entity_key = Column(String(256), nullable=False)

    # Weight snapshot
    computed_weight = Column(Float)
    applied_weight = Column(Float)  # After smoothing/guardrails
    weight_delta = Column(Float)  # Change from previous

    # Components at snapshot time
    viral_component = Column(Float)
    performance_component = Column(Float)
    penalty_component = Column(Float)

    # Flags
    cooldown_active = Column(Boolean, default=False)
    guardrail_triggered = Column(Boolean, default=False)

    recorded_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_weight_history_cat_entity", "category", "entity_type", "entity_key"),
        Index("ix_weight_history_recorded", "recorded_at"),
    )


# =============================================================================
# Phase 8: Human Ops & Governance Layer
# =============================================================================


class ReviewLog(Base):
    """
    Human review decisions for generated content.

    Phase 8.2: Tracks approval, rejection, and edits made by human operators.
    Essential for human-in-the-loop workflow.
    """

    __tablename__ = "review_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    candidate_content_id = Column(Integer, ForeignKey("candidate_contents.id"), nullable=False, index=True)

    # Review decision
    action = Column(String(32), nullable=False)  # "approved", "rejected", "edited"
    reviewer_id = Column(String(64), index=True)  # User/operator identifier

    # Rejection details
    rejection_reason = Column(String(128))  # Enum-like reason code
    rejection_notes = Column(Text)  # Free-form notes

    # Edit tracking
    fields_edited = Column(JSON)  # List of edited fields
    original_values = Column(JSON)  # Values before edit
    edited_values = Column(JSON)  # Values after edit

    # Failure feedback link (optional)
    created_failure_event = Column(Boolean, default=False)
    failure_event_id = Column(Integer, ForeignKey("failure_events.id"))

    # Metadata
    review_duration_seconds = Column(Integer)  # Time spent reviewing
    reviewed_at = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_review_logs_candidate", "candidate_content_id"),
        Index("ix_review_logs_action", "action"),
        Index("ix_review_logs_reviewer", "reviewer_id", "reviewed_at"),
    )


class GovernanceConfig(Base):
    """
    System-wide governance configuration.

    Phase 8.3: Allows operators to control system behavior
    WITHOUT modifying code. Covers rate limits, safety toggles,
    and exploration/exploitation parameters.
    """

    __tablename__ = "governance_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(64), unique=True, nullable=False)

    # === Master Switches (all default OFF) ===
    enable_autonomous_selector = Column(Boolean, default=False)
    enable_performance_learning = Column(Boolean, default=False)  # Phase 6
    enable_failure_feedback = Column(Boolean, default=False)  # Phase 4.5
    enable_auto_upload = Column(Boolean, default=False)

    # === Rate Limits ===
    max_candidates_per_day = Column(Integer, default=50)
    max_uploads_per_day = Column(Integer, default=10)
    max_whisper_retries = Column(Integer, default=3)
    max_gpt_retries = Column(Integer, default=3)
    daily_cost_cap_usd = Column(Float, default=50.0)  # Per-category cost cap

    # === Exploration/Exploitation Controls ===
    # Guardrail limits (non-negotiable minimums/maximums enforced)
    diversity_cap_pct = Column(Float, default=0.40)  # Max 40% dominance (range: 20-50%)
    min_exposure_pct = Column(Float, default=0.05)  # Min 5% exposure (range: 2-10%)
    penalty_impact_cap_pct = Column(Float, default=0.15)  # Max 15% penalty effect (range: 5-20%)
    exploration_rate = Column(Float, default=0.10)  # 10% randomness (range: 5-25%)

    # === Safety Rules ===
    # Autonomous mode requirements
    min_approved_videos_7d = Column(Integer, default=50)  # Min approved videos in 7 days
    max_error_rate_pct = Column(Float, default=0.20)  # Max 20% error rate
    auto_fallback_to_shadow = Column(Boolean, default=True)  # Auto-disable if rules violated

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    updated_by = Column(String(64))  # Who made last change


class FrozenPattern(Base):
    """
    Patterns frozen by human operators.

    Phase 8.3: Frozen patterns remain available but their selector
    weight is reduced to minimum exposure only. Performance and
    penalty scores are still recorded for observation.
    """

    __tablename__ = "frozen_patterns"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(64), nullable=False, index=True)
    entity_type = Column(String(32), nullable=False)  # "structure", "hook", or "title"
    entity_key = Column(String(256), nullable=False)

    # Freeze status
    is_frozen = Column(Boolean, default=True)
    freeze_reason = Column(Text)

    # Operator info
    frozen_by = Column(String(64))  # Who froze it
    frozen_at = Column(DateTime, default=datetime.utcnow)

    # Unfreeze tracking
    unfrozen_by = Column(String(64))
    unfrozen_at = Column(DateTime)

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("category", "entity_type", "entity_key", name="uq_frozen_pattern"),
        Index("ix_frozen_patterns_active", "category", "is_frozen"),
    )


class DecisionAuditTrail(Base):
    """
    Comprehensive audit trail for all system decisions.

    Phase 8: Enables full traceability of AI decisions, human overrides,
    and governance changes. Essential for trust and debugging.
    """

    __tablename__ = "decision_audit_trail"

    id = Column(Integer, primary_key=True, autoincrement=True)

    # Decision identification
    decision_type = Column(String(64), nullable=False, index=True)
    # Types: "content_generation", "autonomous_selection", "human_review",
    #        "governance_change", "pattern_freeze", "auto_fallback"

    category = Column(String(64), index=True)

    # Reference to related entity
    reference_type = Column(String(64))  # "candidate_content", "selection_decision", etc.
    reference_id = Column(Integer)

    # Decision details
    action = Column(String(64), nullable=False)  # What happened
    actor_type = Column(String(32))  # "system", "autonomous", "human"
    actor_id = Column(String(64))  # User ID if human

    # Before/after state
    previous_state = Column(JSON)
    new_state = Column(JSON)

    # Reasoning
    reason = Column(Text)
    explanation_json = Column(JSON)  # Structured explanation data

    # Context
    session_id = Column(String(64))
    triggered_by = Column(String(128))  # What caused this decision

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_audit_trail_type_created", "decision_type", "created_at"),
        Index("ix_audit_trail_category", "category", "created_at"),
        Index("ix_audit_trail_actor", "actor_type", "actor_id"),
    )


class UploadQueue(Base):
    """
    Queue of approved content awaiting upload.

    Phase 8.2: Links approved candidates to the upload pipeline.
    Tracks upload status and any errors.
    """

    __tablename__ = "upload_queue"

    id = Column(Integer, primary_key=True, autoincrement=True)
    candidate_content_id = Column(Integer, ForeignKey("candidate_contents.id"), nullable=False, unique=True)
    category = Column(String(64), nullable=False, index=True)

    # Queue status
    status = Column(String(32), default="pending", index=True)
    # Statuses: "pending", "processing", "uploaded", "failed", "cancelled"

    priority = Column(Integer, default=0)  # Higher = more urgent

    # Scheduling
    scheduled_at = Column(DateTime)  # When to upload (optional)

    # Upload tracking
    upload_attempts = Column(Integer, default=0)
    last_attempt_at = Column(DateTime)
    last_error = Column(Text)

    # Result
    uploaded_video_id = Column(String(32))  # YouTube video ID after upload
    uploaded_at = Column(DateTime)

    # Approval info
    approved_by = Column(String(64))
    approved_at = Column(DateTime)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index("ix_upload_queue_status", "status", "priority"),
        Index("ix_upload_queue_category_status", "category", "status"),
    )


class DailyMetrics(Base):
    """
    Daily aggregated metrics for dashboard display.

    Phase 8.1: Pre-computed metrics for fast dashboard loading.
    Updated periodically by background jobs.
    """

    __tablename__ = "daily_metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(64), nullable=False)
    metric_date = Column(Date, nullable=False)

    # Generation metrics
    candidates_generated = Column(Integer, default=0)
    candidates_approved = Column(Integer, default=0)
    candidates_rejected = Column(Integer, default=0)
    candidates_edited = Column(Integer, default=0)

    # Upload metrics
    videos_uploaded = Column(Integer, default=0)
    upload_failures = Column(Integer, default=0)

    # Performance metrics (24h NPS averages)
    avg_nps_score = Column(Float)
    avg_retention_3s = Column(Float)
    avg_watch_ratio = Column(Float)
    avg_engagement_rate = Column(Float)

    # Failure metrics
    failure_events_count = Column(Integer, default=0)
    failure_events_by_type = Column(JSON)  # {failure_type: count}

    # Cost metrics
    whisper_cost_usd = Column(Float, default=0.0)
    gpt_cost_usd = Column(Float, default=0.0)
    total_cost_usd = Column(Float, default=0.0)

    # Diversity metrics
    structure_distribution = Column(JSON)  # {structure: count}
    hook_distribution = Column(JSON)  # {hook: count}
    dominance_alerts = Column(JSON)  # List of patterns exceeding threshold

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("category", "metric_date", name="uq_daily_metrics_cat_date"),
        Index("ix_daily_metrics_date", "metric_date"),
    )
