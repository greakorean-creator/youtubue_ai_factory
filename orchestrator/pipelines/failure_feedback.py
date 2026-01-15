"""
Failure Feedback Pipeline Orchestration.

Phase 4.5: Quality & Learning Loop (Failure-Aware Feedback Engine)

This pipeline captures and attributes failure signals WITHOUT affecting
generation. All outputs are stored, logged, and observed only.

IMPORTANT: This pipeline is DISABLED BY DEFAULT.
Enable via config: ENABLE_FAILURE_FEEDBACK = True

Pipeline Steps:
1. fetch_eligible_videos() - Get videos with performance data
2. detect_failures() - Identify failure signals
3. attribute_failures() - Map failures to entities
4. update_penalties() - Accumulate penalty scores (EMA)
5. generate_diagnostics() - Create human-readable reports
6. log_all_actions() - Store audit trail

This pipeline is:
- Explicitly triggered (not automatic)
- Read-only to generation
- Safe to re-run (idempotent)
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select, func

from src.config import get_settings
from src.database.connection import get_db_session
from src.database.models import (
    UploadedVideo,
    VideoPerformanceSnapshot,
    CandidateContent,
    FailureEvent,
    FailureAttribution as FailureAttributionModel,
    PenaltyScore,
    FailureFeedbackConfig,
)
from src.utils.logger import get_logger

from youtube_ai_factory.core.feedback.failure_detection import (
    FailureThresholds,
    DetectedFailure,
    detect_failures,
)
from youtube_ai_factory.core.feedback.failure_attribution import (
    FailureBlame,
    attribute_failure,
    batch_attribute_failures,
)
from youtube_ai_factory.core.feedback.penalty_update import (
    PenaltyConfig,
    batch_update_penalties,
    apply_penalty_decay,
)
from youtube_ai_factory.core.feedback.diagnostics import (
    generate_failure_explanation,
    format_failure_report,
)

logger = get_logger(__name__)


def is_failure_feedback_enabled(category: Optional[str] = None) -> bool:
    """
    Check if failure feedback is enabled.

    Args:
        category: Optional category to check

    Returns:
        True if enabled, False otherwise
    """
    # Check global setting first
    settings = get_settings()
    global_enabled = getattr(settings, "enable_failure_feedback", False)

    if not global_enabled:
        return False

    # Check category-specific setting
    if category:
        with get_db_session() as session:
            config = session.execute(
                select(FailureFeedbackConfig).where(
                    FailureFeedbackConfig.category == category
                )
            ).scalar_one_or_none()

            if config:
                return config.enable_failure_feedback

    return global_enabled


def fetch_eligible_videos(
    category: Optional[str] = None,
    min_hours: int = 24,
    max_hours: int = 168,
    dry_run: bool = False,
) -> List[Dict[str, Any]]:
    """
    Fetch videos eligible for failure analysis.

    Args:
        category: Optional category filter
        min_hours: Minimum hours since upload
        max_hours: Maximum hours since upload
        dry_run: If True, preview without executing

    Returns:
        List of video metadata dicts
    """
    print(f"\n{'[DRY RUN] ' if dry_run else ''}Fetching eligible videos for failure analysis...")

    if dry_run:
        print(f"Would fetch videos {min_hours}h - {max_hours}h since upload")
        return []

    now = datetime.utcnow()
    min_time = now - timedelta(hours=max_hours)
    max_time = now - timedelta(hours=min_hours)

    videos = []

    with get_db_session() as session:
        query = (
            select(UploadedVideo, CandidateContent)
            .join(CandidateContent, UploadedVideo.candidate_content_id == CandidateContent.id)
            .where(UploadedVideo.uploaded_at >= min_time)
            .where(UploadedVideo.uploaded_at <= max_time)
        )

        if category:
            query = query.where(UploadedVideo.category == category)

        results = session.execute(query).all()

        for uv, cc in results:
            hours_since = int((now - uv.uploaded_at).total_seconds() / 3600)

            videos.append({
                "video_id": uv.youtube_video_id,
                "candidate_content_id": uv.candidate_content_id,
                "category": uv.category,
                "structure_template": uv.structure_template or cc.structure_template,
                "hook_type": uv.hook_type or cc.hook_type,
                "title_pattern": uv.title_pattern,
                "title": cc.title,
                "hook_text": cc.hook_text,
                "has_cta": cc.has_cta,
                "uploaded_at": uv.uploaded_at,
                "hours_since_upload": hours_since,
            })

    print(f"Found {len(videos)} eligible videos")
    return videos


def get_performance_data(
    video_ids: List[str],
    dry_run: bool = False,
) -> Dict[str, Dict[str, Any]]:
    """
    Get performance snapshots for videos.

    Args:
        video_ids: List of video IDs
        dry_run: If True, preview without executing

    Returns:
        Dict mapping video_id to performance snapshot
    """
    print(f"\n{'[DRY RUN] ' if dry_run else ''}Getting performance data...")

    if dry_run:
        print(f"Would get performance data for {len(video_ids)} videos")
        return {}

    snapshots = {}

    with get_db_session() as session:
        for video_id in video_ids:
            result = session.execute(
                select(VideoPerformanceSnapshot)
                .where(VideoPerformanceSnapshot.video_id == video_id)
                .order_by(VideoPerformanceSnapshot.hours_since_upload.desc())
                .limit(1)
            ).scalar_one_or_none()

            if result:
                snapshots[video_id] = {
                    "hours_since_upload": result.hours_since_upload,
                    "views": result.views,
                    "retention_3s": result.retention_3s,
                    "avg_watch_ratio": result.avg_watch_ratio,
                    "engagement_rate": result.engagement_rate,
                    "view_velocity": result.view_velocity,
                    "likes": result.likes,
                    "comments": result.comments,
                }

    print(f"Got performance data for {len(snapshots)}/{len(video_ids)} videos")
    return snapshots


def get_usage_stats(
    category: str,
    days: int = 7,
) -> Dict[str, Any]:
    """
    Get pattern usage statistics for fatigue detection.

    Args:
        category: Content category
        days: Days to look back

    Returns:
        Usage stats dict
    """
    cutoff = datetime.utcnow() - timedelta(days=days)

    with get_db_session() as session:
        # Count hook usage
        hook_usage = {}
        hook_results = session.execute(
            select(
                CandidateContent.hook_type,
                func.count(CandidateContent.id).label("count"),
            )
            .where(
                CandidateContent.category == category,
                CandidateContent.created_at >= cutoff,
            )
            .group_by(CandidateContent.hook_type)
        ).all()

        for hook_type, count in hook_results:
            if hook_type:
                hook_usage[hook_type] = count

        # Count structure usage
        structure_usage = {}
        struct_results = session.execute(
            select(
                CandidateContent.structure_template,
                func.count(CandidateContent.id).label("count"),
            )
            .where(
                CandidateContent.category == category,
                CandidateContent.created_at >= cutoff,
            )
            .group_by(CandidateContent.structure_template)
        ).all()

        for structure, count in struct_results:
            if structure:
                structure_usage[structure] = count

    return {
        "hook_usage": hook_usage,
        "structure_usage": structure_usage,
        "title_pattern_usage": {},  # Would need pattern extraction
    }


def run_failure_detection(
    videos: List[Dict[str, Any]],
    performance_data: Dict[str, Dict[str, Any]],
    category: str,
    dry_run: bool = False,
) -> List[DetectedFailure]:
    """
    Run failure detection on videos.

    Args:
        videos: Video metadata list
        performance_data: Performance snapshots
        category: Content category
        dry_run: If True, preview without executing

    Returns:
        List of detected failures
    """
    print(f"\n{'[DRY RUN] ' if dry_run else ''}Running failure detection...")

    if dry_run:
        print(f"Would detect failures for {len(videos)} videos")
        return []

    # Get thresholds from config
    thresholds = _get_failure_thresholds(category)
    usage_stats = get_usage_stats(category)

    all_failures = []

    for video in videos:
        video_id = video["video_id"]

        if video_id not in performance_data:
            continue

        perf = performance_data[video_id]

        failures = detect_failures(
            video_id=video_id,
            category=category,
            performance_snapshot=perf,
            content_metadata=video,
            usage_stats=usage_stats,
            thresholds=thresholds,
        )

        all_failures.extend(failures)

        if failures:
            print(f"  {video_id}: {len(failures)} failures detected")

    print(f"Total failures detected: {len(all_failures)}")
    return all_failures


def run_failure_attribution(
    failures: List[DetectedFailure],
    videos: List[Dict[str, Any]],
    dry_run: bool = False,
) -> List[FailureBlame]:
    """
    Attribute failures to content entities.

    Args:
        failures: Detected failures
        videos: Video metadata (for entity info)
        dry_run: If True, preview without executing

    Returns:
        List of FailureBlame objects
    """
    print(f"\n{'[DRY RUN] ' if dry_run else ''}Running failure attribution...")

    if dry_run:
        print(f"Would attribute {len(failures)} failures")
        return []

    # Build video lookup
    video_lookup = {v["video_id"]: v for v in videos}

    attributions = []

    for failure in failures:
        video = video_lookup.get(failure.video_id, {})

        blame = attribute_failure(
            failure=failure,
            structure_template=video.get("structure_template", "unknown"),
            hook_type=video.get("hook_type", "unknown"),
            title_pattern=video.get("title_pattern", "unknown"),
        )
        attributions.append(blame)

    print(f"Attributed {len(attributions)} failures")
    return attributions


def update_penalty_scores(
    attributions: List[FailureBlame],
    category: str,
    dry_run: bool = False,
) -> Dict[str, int]:
    """
    Update penalty scores from attributions.

    Args:
        attributions: List of FailureBlame objects
        category: Content category
        dry_run: If True, preview without executing

    Returns:
        Dict with update counts
    """
    print(f"\n{'[DRY RUN] ' if dry_run else ''}Updating penalty scores...")

    if dry_run:
        print("Would update penalty scores")
        return {"structure": 0, "hook": 0, "title": 0}

    # Get current penalties
    current_penalties = _load_current_penalties(category)

    # Get config
    penalty_config = _get_penalty_config(category)

    # Batch update
    updates = batch_update_penalties(attributions, current_penalties, penalty_config)

    # Persist updates
    counts = {"structure": 0, "hook": 0, "title": 0}

    with get_db_session() as session:
        for update in updates:
            _persist_penalty_update(session, update, category)
            counts[update.entity_type] += 1

    print(f"Updated penalties: {counts}")
    return counts


def log_failures_and_attributions(
    failures: List[DetectedFailure],
    attributions: List[FailureBlame],
    dry_run: bool = False,
) -> int:
    """
    Persist failures and attributions to database.

    Args:
        failures: Detected failures
        attributions: Failure attributions
        dry_run: If True, preview without executing

    Returns:
        Number of records created
    """
    print(f"\n{'[DRY RUN] ' if dry_run else ''}Logging failures and attributions...")

    if dry_run:
        print(f"Would log {len(failures)} failures and {len(attributions)} attributions")
        return 0

    count = 0

    with get_db_session() as session:
        # Create failure events
        failure_id_map = {}

        for failure in failures:
            event = FailureEvent(
                video_id=failure.video_id,
                category=failure.category,
                failure_type=failure.failure_type.value,
                failure_subtype=failure.subtype,
                severity=failure.severity,
                confidence=failure.confidence,
                detected_at=failure.detected_at,
                hours_since_upload=failure.hours_since_upload,
                metrics_snapshot=failure.metrics_snapshot,
                explanation=failure.explanation,
            )
            session.add(event)
            session.flush()
            failure_id_map[failure.video_id] = event.id
            count += 1

        # Create attributions
        for attr in attributions:
            failure_id = failure_id_map.get(attr.video_id)
            if failure_id:
                attribution = FailureAttributionModel(
                    failure_event_id=failure_id,
                    video_id=attr.video_id,
                    category=attr.category,
                    structure_template=attr.structure_template,
                    structure_blame=attr.structure_blame,
                    hook_type=attr.hook_type,
                    hook_blame=attr.hook_blame,
                    title_pattern=attr.title_pattern,
                    title_blame=attr.title_blame,
                    structure_penalty=attr.structure_penalty,
                    hook_penalty=attr.hook_penalty,
                    title_penalty=attr.title_penalty,
                    confidence=attr.confidence,
                    attribution_reason=attr.attribution_reason,
                )
                session.add(attribution)
                count += 1

    print(f"Logged {count} records")
    return count


def run_failure_feedback_pipeline(
    category: Optional[str] = None,
    dry_run: bool = False,
    force: bool = False,
) -> Dict[str, Any]:
    """
    Run the full failure feedback pipeline.

    IMPORTANT: This pipeline is DISABLED BY DEFAULT.
    Use force=True to override the enabled check.

    Args:
        category: Optional category filter
        dry_run: If True, preview without executing
        force: If True, run even if disabled

    Returns:
        Summary of pipeline results
    """
    settings = get_settings()
    categories = [category] if category else settings.categories_list

    summary = {
        "videos_analyzed": 0,
        "failures_detected": 0,
        "attributions_made": 0,
        "penalties_updated": {"structure": 0, "hook": 0, "title": 0},
        "records_logged": 0,
        "skipped_categories": [],
        "enabled": False,
    }

    for cat in categories:
        print(f"\n{'=' * 50}")
        print(f"Processing category: {cat}")
        print("=" * 50)

        # Check if enabled
        if not force and not is_failure_feedback_enabled(cat):
            print(f"Failure feedback DISABLED for {cat}. Use force=True to override.")
            summary["skipped_categories"].append(cat)
            continue

        summary["enabled"] = True

        # 1. Fetch eligible videos
        videos = fetch_eligible_videos(category=cat, dry_run=dry_run)
        summary["videos_analyzed"] += len(videos)

        if not videos and not dry_run:
            print(f"No eligible videos for {cat}, skipping...")
            continue

        video_ids = [v["video_id"] for v in videos]

        # 2. Get performance data
        performance_data = get_performance_data(video_ids, dry_run=dry_run)

        if not performance_data and not dry_run:
            print(f"No performance data for {cat}, skipping...")
            continue

        # 3. Detect failures
        failures = run_failure_detection(videos, performance_data, cat, dry_run=dry_run)
        summary["failures_detected"] += len(failures)

        if not failures and not dry_run:
            print(f"No failures detected for {cat}")
            continue

        # 4. Attribute failures
        attributions = run_failure_attribution(failures, videos, dry_run=dry_run)
        summary["attributions_made"] += len(attributions)

        # 5. Update penalty scores
        penalty_counts = update_penalty_scores(attributions, cat, dry_run=dry_run)
        for key in penalty_counts:
            summary["penalties_updated"][key] += penalty_counts[key]

        # 6. Log everything
        logged = log_failures_and_attributions(failures, attributions, dry_run=dry_run)
        summary["records_logged"] += logged

        # 7. Generate report (for logging)
        if not dry_run and failures:
            report = format_failure_report(failures, attributions, cat)
            print(f"\n{report}")

    return summary


# --- Helper Functions ---


def _get_failure_thresholds(category: str) -> FailureThresholds:
    """Get failure thresholds for category."""
    with get_db_session() as session:
        config = session.execute(
            select(FailureFeedbackConfig).where(
                FailureFeedbackConfig.category == category
            )
        ).scalar_one_or_none()

        if config:
            return FailureThresholds(
                ctr_failure_threshold=config.ctr_failure_threshold,
                retention_3s_failure_threshold=config.retention_3s_failure_threshold,
                watch_ratio_failure_threshold=config.watch_ratio_failure_threshold,
                velocity_stall_threshold=config.velocity_stall_threshold,
                hook_overuse_threshold=config.hook_overuse_threshold,
                title_pattern_fatigue_threshold=config.title_pattern_fatigue_threshold,
            )

    return FailureThresholds()


def _get_penalty_config(category: str) -> PenaltyConfig:
    """Get penalty config for category."""
    with get_db_session() as session:
        config = session.execute(
            select(FailureFeedbackConfig).where(
                FailureFeedbackConfig.category == category
            )
        ).scalar_one_or_none()

        if config:
            return PenaltyConfig(
                min_samples=config.min_failure_samples,
                max_penalty_per_update=config.max_penalty_per_update,
                ema_alpha=config.penalty_ema_alpha,
            )

    return PenaltyConfig()


def _load_current_penalties(category: str) -> Dict[str, Dict[str, Any]]:
    """Load current penalty scores for category."""
    penalties = {}

    with get_db_session() as session:
        results = session.execute(
            select(PenaltyScore).where(PenaltyScore.category == category)
        ).scalars().all()

        for p in results:
            key = f"{p.category}:{p.entity_type}:{p.entity_key}"
            penalties[key] = {
                "penalty_score": p.penalty_score,
                "ema_penalty": p.ema_penalty,
                "sample_count": p.sample_count,
            }

    return penalties


def _persist_penalty_update(session, update, category: str) -> None:
    """Persist a penalty update to database."""
    existing = session.execute(
        select(PenaltyScore).where(
            PenaltyScore.category == category,
            PenaltyScore.entity_type == update.entity_type,
            PenaltyScore.entity_key == update.entity_key,
        )
    ).scalar_one_or_none()

    if existing:
        existing.penalty_score = update.new_penalty
        existing.ema_penalty = update.new_ema
        existing.sample_count = update.sample_count
        existing.last_updated = datetime.utcnow()
        existing.last_failure_at = datetime.utcnow()
    else:
        score = PenaltyScore(
            category=category,
            entity_type=update.entity_type,
            entity_key=update.entity_key,
            penalty_score=update.new_penalty,
            ema_penalty=update.new_ema,
            sample_count=update.sample_count,
            last_failure_at=datetime.utcnow(),
        )
        session.add(score)


def get_penalty_report(category: Optional[str] = None) -> Dict[str, Any]:
    """
    Get penalty score report for review.

    Args:
        category: Optional category filter

    Returns:
        Report dict with penalty scores
    """
    with get_db_session() as session:
        query = select(PenaltyScore)
        if category:
            query = query.where(PenaltyScore.category == category)

        results = session.execute(query).scalars().all()

        return {
            "penalties": [
                {
                    "category": p.category,
                    "entity_type": p.entity_type,
                    "entity_key": p.entity_key,
                    "penalty_score": p.penalty_score,
                    "ema_penalty": p.ema_penalty,
                    "sample_count": p.sample_count,
                    "last_updated": p.last_updated.isoformat() if p.last_updated else None,
                }
                for p in sorted(results, key=lambda x: -x.penalty_score)
            ],
            "total_entities": len(results),
            "high_penalty_count": sum(1 for p in results if p.penalty_score >= 0.5),
        }
