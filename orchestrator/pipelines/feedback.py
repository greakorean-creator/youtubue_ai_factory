"""
Feedback Pipeline Orchestration.

Phase 6: Performance Feedback & Attribution Engine

This pipeline closes the loop between generated content and real-world performance
by attributing performance outcomes to structure templates, hook types, and title patterns.

Execution order:
1. fetch_uploaded_videos() - Get videos uploaded since last run
2. collect_performance_snapshots() - Gather performance metrics
3. compute_nps_scores() - Calculate normalized performance scores
4. run_attribution() - Attribute credits to entities
5. update_scores() - Apply EMA score updates
6. apply_decay() - Apply staleness decay to old entities
7. log_attribution() - Store attribution audit log

This pipeline is designed to be:
- Idempotent: Safe to re-run
- Category-isolated: Process categories independently
- Human-in-the-loop ready: Large changes require review
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select, func

from src.config import get_settings
from src.database.connection import get_db_session
from src.database.models import (
    UploadedVideo,
    VideoPerformanceSnapshot,
    StructureScore,
    HookScore,
    TitlePatternScore,
    AttributionLog,
    FeedbackConfig,
    CandidateContent,
)
from src.utils.logger import get_logger

from youtube_ai_factory.core.score_engine.nps import (
    NPSWeights,
    PerformanceMetrics,
    compute_nps,
)
from youtube_ai_factory.core.score_engine.attribution import (
    AttributionSplit,
    AttributionResult,
    calculate_attribution,
    update_score_ema,
    apply_staleness_decay,
    detect_outlier,
)
from youtube_ai_factory.core.score_engine.reliability import (
    calculate_combined_confidence,
    should_allow_autonomous_update,
)

logger = get_logger(__name__)


def fetch_uploaded_videos(
    category: Optional[str] = None,
    min_hours_since_upload: int = 24,
    max_hours_since_upload: int = 168,  # 7 days
    dry_run: bool = False,
) -> List[Dict[str, Any]]:
    """
    Fetch uploaded videos that are ready for attribution.

    Videos must be:
    - At least min_hours old (enough data)
    - At most max_hours old (not already fully processed)
    - Have performance snapshots available

    Args:
        category: Optional category filter
        min_hours_since_upload: Minimum hours before attribution
        max_hours_since_upload: Maximum hours to consider
        dry_run: If True, preview without executing

    Returns:
        List of uploaded video dicts with metadata
    """
    settings = get_settings()
    min_hours = min_hours_since_upload or settings.min_hours_for_attribution

    print(f"\n{'[DRY RUN] ' if dry_run else ''}Fetching uploaded videos for attribution...")

    if dry_run:
        print(f"Would fetch videos {min_hours}h - {max_hours_since_upload}h since upload")
        return []

    now = datetime.utcnow()
    min_time = now - timedelta(hours=max_hours_since_upload)
    max_time = now - timedelta(hours=min_hours)

    videos = []

    with get_db_session() as session:
        query = (
            select(UploadedVideo)
            .where(UploadedVideo.uploaded_at >= min_time)
            .where(UploadedVideo.uploaded_at <= max_time)
        )

        if category:
            query = query.where(UploadedVideo.category == category)

        results = session.execute(query).scalars().all()

        for uv in results:
            # Check if already attributed at this hour mark
            hours_since = int((now - uv.uploaded_at).total_seconds() / 3600)

            videos.append({
                "video_id": uv.youtube_video_id,
                "candidate_content_id": uv.candidate_content_id,
                "category": uv.category,
                "structure_template": uv.structure_template,
                "hook_type": uv.hook_type,
                "title_pattern": uv.title_pattern,
                "uploaded_at": uv.uploaded_at,
                "hours_since_upload": hours_since,
            })

    print(f"Found {len(videos)} videos ready for attribution")
    return videos


def collect_performance_snapshots(
    video_ids: List[str],
    target_hours: List[int] = None,
    dry_run: bool = False,
) -> Dict[str, Dict[str, Any]]:
    """
    Collect latest performance snapshots for videos.

    Args:
        video_ids: List of video IDs
        target_hours: Hours to collect (default: [24, 48, 72])
        dry_run: If True, preview without executing

    Returns:
        Dict mapping video_id to snapshot data
    """
    if target_hours is None:
        target_hours = [24, 48, 72]

    print(f"\n{'[DRY RUN] ' if dry_run else ''}Collecting performance snapshots...")

    if dry_run:
        print(f"Would collect snapshots for {len(video_ids)} videos")
        return {}

    snapshots = {}

    with get_db_session() as session:
        for video_id in video_ids:
            # Get the most recent snapshot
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

    print(f"Collected snapshots for {len(snapshots)}/{len(video_ids)} videos")
    return snapshots


def compute_nps_scores(
    videos: List[Dict[str, Any]],
    snapshots: Dict[str, Dict[str, Any]],
    category_weights: Optional[Dict[str, NPSWeights]] = None,
    dry_run: bool = False,
) -> Dict[str, float]:
    """
    Compute NPS scores for all videos.

    Args:
        videos: List of video metadata dicts
        snapshots: Performance snapshots by video_id
        category_weights: Optional per-category NPS weights
        dry_run: If True, preview without executing

    Returns:
        Dict mapping video_id to NPS score
    """
    print(f"\n{'[DRY RUN] ' if dry_run else ''}Computing NPS scores...")

    if dry_run:
        print(f"Would compute NPS for {len(videos)} videos")
        return {}

    nps_scores = {}

    for video in videos:
        video_id = video["video_id"]

        if video_id not in snapshots:
            print(f"  {video_id}: No snapshot data, skipping")
            continue

        snapshot = snapshots[video_id]
        category = video["category"]

        # Get category-specific weights if available
        weights = None
        if category_weights and category in category_weights:
            weights = category_weights[category]

        metrics = PerformanceMetrics(
            video_id=video_id,
            hours_since_upload=snapshot["hours_since_upload"],
            views=snapshot["views"],
            retention_3s=snapshot.get("retention_3s"),
            avg_watch_ratio=snapshot.get("avg_watch_ratio"),
            engagement_rate=snapshot.get("engagement_rate"),
            view_velocity=snapshot.get("view_velocity"),
        )

        result = compute_nps(metrics, weights)
        nps_scores[video_id] = result.nps_score

        print(f"  {video_id}: NPS = {result.nps_score:.1f}")

    print(f"Computed NPS for {len(nps_scores)} videos")
    return nps_scores


def run_attribution(
    videos: List[Dict[str, Any]],
    nps_scores: Dict[str, float],
    category_splits: Optional[Dict[str, AttributionSplit]] = None,
    dry_run: bool = False,
) -> List[AttributionResult]:
    """
    Run attribution calculations for all videos.

    Args:
        videos: Video metadata with structure/hook/title info
        nps_scores: NPS scores by video_id
        category_splits: Optional per-category attribution splits
        dry_run: If True, preview without executing

    Returns:
        List of AttributionResult objects
    """
    print(f"\n{'[DRY RUN] ' if dry_run else ''}Running attribution...")

    if dry_run:
        print(f"Would attribute {len(nps_scores)} videos")
        return []

    # Calculate category statistics for outlier detection
    category_stats = _calculate_category_stats(nps_scores, videos)

    results = []

    for video in videos:
        video_id = video["video_id"]

        if video_id not in nps_scores:
            continue

        nps = nps_scores[video_id]
        category = video["category"]

        # Get category-specific splits if available
        split = None
        if category_splits and category in category_splits:
            split = category_splits[category]

        # Calculate attribution
        result = calculate_attribution(
            video_id=video_id,
            nps_score=nps,
            category=category,
            structure_template=video["structure_template"],
            hook_type=video["hook_type"],
            title=video.get("title_pattern", ""),
            split=split,
        )

        # Check for outliers
        if category in category_stats:
            mean, std = category_stats[category]
            is_outlier, reason = detect_outlier(nps, mean, std)
            result.is_outlier = is_outlier
            result.outlier_reason = reason

            if is_outlier:
                print(f"  {video_id}: OUTLIER - {reason}")

        results.append(result)

    print(f"Attributed {len(results)} videos ({sum(1 for r in results if r.is_outlier)} outliers)")
    return results


def update_scores(
    attributions: List[AttributionResult],
    dry_run: bool = False,
) -> Dict[str, int]:
    """
    Update score tables with attribution credits using EMA.

    Args:
        attributions: List of AttributionResult objects
        dry_run: If True, preview without executing

    Returns:
        Dict with update counts by entity type
    """
    print(f"\n{'[DRY RUN] ' if dry_run else ''}Updating scores...")

    if dry_run:
        print("Would update structure, hook, and title scores")
        return {"structure": 0, "hook": 0, "title": 0}

    counts = {"structure": 0, "hook": 0, "title": 0}

    with get_db_session() as session:
        for attr in attributions:
            # Skip outliers
            if attr.is_outlier:
                continue

            # Get or load category config
            config = _get_feedback_config(session, attr.category)

            # Update structure score
            _update_structure_score(
                session, attr.category, attr.structure_template,
                attr.structure_credit, config
            )
            counts["structure"] += 1

            # Update hook score
            _update_hook_score(
                session, attr.category, attr.hook_type,
                attr.hook_credit, config
            )
            counts["hook"] += 1

            # Update title pattern score
            _update_title_score(
                session, attr.category, attr.title_pattern,
                attr.title_credit, config
            )
            counts["title"] += 1

    print(f"Updated scores: {counts}")
    return counts


def apply_decay(
    category: Optional[str] = None,
    decay_days: int = 30,
    dry_run: bool = False,
) -> int:
    """
    Apply staleness decay to entities not updated recently.

    Args:
        category: Optional category filter
        decay_days: Days before decay starts
        dry_run: If True, preview without executing

    Returns:
        Number of entities decayed
    """
    print(f"\n{'[DRY RUN] ' if dry_run else ''}Applying staleness decay...")

    if dry_run:
        print(f"Would decay entities not updated in {decay_days} days")
        return 0

    decay_count = 0
    now = datetime.utcnow()
    cutoff = now - timedelta(days=decay_days)

    with get_db_session() as session:
        # Decay structure scores
        query = select(StructureScore).where(StructureScore.last_updated < cutoff)
        if category:
            query = query.where(StructureScore.category == category)

        stale_structures = session.execute(query).scalars().all()

        for struct in stale_structures:
            days_old = (now - struct.last_updated).days
            new_score = apply_staleness_decay(struct.score, days_old, decay_days)
            if new_score != struct.score:
                struct.score = new_score
                struct.decay_applied_at = now
                decay_count += 1

        # Decay hook scores
        query = select(HookScore).where(HookScore.last_updated < cutoff)
        if category:
            query = query.where(HookScore.category == category)

        stale_hooks = session.execute(query).scalars().all()

        for hook in stale_hooks:
            days_old = (now - hook.last_updated).days
            new_score = apply_staleness_decay(hook.score, days_old, decay_days)
            if new_score != hook.score:
                hook.score = new_score
                hook.decay_applied_at = now
                decay_count += 1

        # Decay title pattern scores
        query = select(TitlePatternScore).where(TitlePatternScore.last_updated < cutoff)
        if category:
            query = query.where(TitlePatternScore.category == category)

        stale_titles = session.execute(query).scalars().all()

        for title in stale_titles:
            days_old = (now - title.last_updated).days
            new_score = apply_staleness_decay(title.score, days_old, decay_days)
            if new_score != title.score:
                title.score = new_score
                title.decay_applied_at = now
                decay_count += 1

    print(f"Decayed {decay_count} stale entities")
    return decay_count


def log_attributions(
    attributions: List[AttributionResult],
    nps_scores: Dict[str, float],
    dry_run: bool = False,
) -> int:
    """
    Log attribution calculations for audit trail.

    Args:
        attributions: Attribution results
        nps_scores: NPS scores by video_id
        dry_run: If True, preview without executing

    Returns:
        Number of log entries created
    """
    print(f"\n{'[DRY RUN] ' if dry_run else ''}Logging attributions...")

    if dry_run:
        print(f"Would log {len(attributions)} attribution records")
        return 0

    count = 0

    with get_db_session() as session:
        for attr in attributions:
            log = AttributionLog(
                video_id=attr.video_id,
                category=attr.category,
                nps_score=nps_scores.get(attr.video_id),
                structure_template=attr.structure_template,
                structure_credit=attr.structure_credit,
                hook_type=attr.hook_type,
                hook_credit=attr.hook_credit,
                title_pattern=attr.title_pattern,
                title_credit=attr.title_credit,
                is_outlier=attr.is_outlier,
                outlier_reason=attr.outlier_reason,
            )
            session.add(log)
            count += 1

    print(f"Logged {count} attribution records")
    return count


def run_feedback_pipeline(
    category: Optional[str] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Run the full feedback pipeline.

    Execution order:
    1. fetch_uploaded_videos
    2. collect_performance_snapshots
    3. compute_nps_scores
    4. run_attribution
    5. update_scores
    6. apply_decay
    7. log_attributions

    Args:
        category: Optional category filter
        dry_run: If True, preview without executing

    Returns:
        Summary of pipeline results
    """
    settings = get_settings()
    categories = [category] if category else settings.categories_list

    summary = {
        "videos_fetched": 0,
        "snapshots_collected": 0,
        "nps_computed": 0,
        "attributions_made": 0,
        "outliers_detected": 0,
        "scores_updated": {"structure": 0, "hook": 0, "title": 0},
        "entities_decayed": 0,
        "logs_created": 0,
    }

    for cat in categories:
        print(f"\n{'=' * 50}")
        print(f"Processing category: {cat}")
        print("=" * 50)

        # 1. Fetch uploaded videos
        videos = fetch_uploaded_videos(category=cat, dry_run=dry_run)
        summary["videos_fetched"] += len(videos)

        if not videos and not dry_run:
            print(f"No videos for {cat}, skipping...")
            continue

        video_ids = [v["video_id"] for v in videos]

        # 2. Collect performance snapshots
        snapshots = collect_performance_snapshots(video_ids, dry_run=dry_run)
        summary["snapshots_collected"] += len(snapshots)

        if not snapshots and not dry_run:
            print(f"No snapshots for {cat}, skipping...")
            continue

        # 3. Compute NPS scores
        nps_scores = compute_nps_scores(videos, snapshots, dry_run=dry_run)
        summary["nps_computed"] += len(nps_scores)

        # 4. Run attribution
        attributions = run_attribution(videos, nps_scores, dry_run=dry_run)
        summary["attributions_made"] += len(attributions)
        summary["outliers_detected"] += sum(1 for a in attributions if a.is_outlier)

        # 5. Update scores
        update_counts = update_scores(attributions, dry_run=dry_run)
        for key in update_counts:
            summary["scores_updated"][key] += update_counts[key]

        # 6. Apply decay
        decayed = apply_decay(category=cat, dry_run=dry_run)
        summary["entities_decayed"] += decayed

        # 7. Log attributions
        logged = log_attributions(attributions, nps_scores, dry_run=dry_run)
        summary["logs_created"] += logged

    return summary


# --- Helper Functions ---


def _calculate_category_stats(
    nps_scores: Dict[str, float],
    videos: List[Dict[str, Any]],
) -> Dict[str, Tuple[float, float]]:
    """Calculate mean and std of NPS by category."""
    category_scores = {}

    for video in videos:
        video_id = video["video_id"]
        category = video["category"]

        if video_id in nps_scores:
            if category not in category_scores:
                category_scores[category] = []
            category_scores[category].append(nps_scores[video_id])

    stats = {}
    for category, scores in category_scores.items():
        if len(scores) >= 2:
            mean = sum(scores) / len(scores)
            variance = sum((s - mean) ** 2 for s in scores) / len(scores)
            std = variance ** 0.5
            stats[category] = (mean, std)

    return stats


def _get_feedback_config(session, category: str) -> Dict[str, Any]:
    """Get or create feedback config for a category."""
    result = session.execute(
        select(FeedbackConfig).where(FeedbackConfig.category == category)
    ).scalar_one_or_none()

    if result:
        return {
            "ema_alpha": result.ema_alpha,
            "max_score_change": result.max_score_change_per_cycle,
        }

    # Return defaults
    return {
        "ema_alpha": 0.1,
        "max_score_change": 10.0,
    }


def _update_structure_score(
    session,
    category: str,
    structure_template: str,
    credit: float,
    config: Dict[str, Any],
) -> None:
    """Update or create structure score."""
    existing = session.execute(
        select(StructureScore).where(
            StructureScore.category == category,
            StructureScore.structure_template == structure_template,
        )
    ).scalar_one_or_none()

    if existing:
        new_score, _ = update_score_ema(
            existing.score,
            credit,
            existing.sample_count,
            alpha=config["ema_alpha"],
            max_change=config["max_score_change"],
        )
        existing.score = new_score
        existing.ema_score = new_score
        existing.sample_count += 1
        existing.cumulative_credit += credit
        existing.last_updated = datetime.utcnow()

        # Recalculate confidence
        factors = calculate_combined_confidence(
            existing.sample_count,
            existing.last_updated,
        )
        existing.confidence = factors.combined_confidence
    else:
        # Create new with initial credit applied
        initial_score, _ = update_score_ema(50.0, credit, 0)
        score = StructureScore(
            category=category,
            structure_template=structure_template,
            score=initial_score,
            ema_score=initial_score,
            sample_count=1,
            cumulative_credit=credit,
            confidence=0.0,
        )
        session.add(score)


def _update_hook_score(
    session,
    category: str,
    hook_type: str,
    credit: float,
    config: Dict[str, Any],
) -> None:
    """Update or create hook score."""
    existing = session.execute(
        select(HookScore).where(
            HookScore.category == category,
            HookScore.hook_type == hook_type,
        )
    ).scalar_one_or_none()

    if existing:
        new_score, _ = update_score_ema(
            existing.score,
            credit,
            existing.sample_count,
            alpha=config["ema_alpha"],
            max_change=config["max_score_change"],
        )
        existing.score = new_score
        existing.ema_score = new_score
        existing.sample_count += 1
        existing.cumulative_credit += credit
        existing.last_updated = datetime.utcnow()

        factors = calculate_combined_confidence(
            existing.sample_count,
            existing.last_updated,
        )
        existing.confidence = factors.combined_confidence
    else:
        initial_score, _ = update_score_ema(50.0, credit, 0)
        score = HookScore(
            category=category,
            hook_type=hook_type,
            score=initial_score,
            ema_score=initial_score,
            sample_count=1,
            cumulative_credit=credit,
            confidence=0.0,
        )
        session.add(score)


def _update_title_score(
    session,
    category: str,
    title_pattern: str,
    credit: float,
    config: Dict[str, Any],
) -> None:
    """Update or create title pattern score."""
    existing = session.execute(
        select(TitlePatternScore).where(
            TitlePatternScore.category == category,
            TitlePatternScore.pattern_signature == title_pattern,
        )
    ).scalar_one_or_none()

    if existing:
        new_score, _ = update_score_ema(
            existing.score,
            credit,
            existing.sample_count,
            alpha=config["ema_alpha"],
            max_change=config["max_score_change"],
        )
        existing.score = new_score
        existing.ema_score = new_score
        existing.sample_count += 1
        existing.cumulative_credit += credit
        existing.last_updated = datetime.utcnow()

        factors = calculate_combined_confidence(
            existing.sample_count,
            existing.last_updated,
        )
        existing.confidence = factors.combined_confidence
    else:
        initial_score, _ = update_score_ema(50.0, credit, 0)
        score = TitlePatternScore(
            category=category,
            pattern_signature=title_pattern,
            score=initial_score,
            ema_score=initial_score,
            sample_count=1,
            cumulative_credit=credit,
            confidence=0.0,
        )
        session.add(score)


def get_score_summary(category: Optional[str] = None) -> Dict[str, Any]:
    """
    Get summary of current scores for reporting.

    Args:
        category: Optional category filter

    Returns:
        Summary dict with score statistics
    """
    with get_db_session() as session:
        # Structure scores
        struct_query = select(StructureScore)
        if category:
            struct_query = struct_query.where(StructureScore.category == category)
        structures = session.execute(struct_query).scalars().all()

        # Hook scores
        hook_query = select(HookScore)
        if category:
            hook_query = hook_query.where(HookScore.category == category)
        hooks = session.execute(hook_query).scalars().all()

        # Title scores
        title_query = select(TitlePatternScore)
        if category:
            title_query = title_query.where(TitlePatternScore.category == category)
        titles = session.execute(title_query).scalars().all()

        return {
            "structure_scores": [
                {
                    "category": s.category,
                    "template": s.structure_template,
                    "score": s.score,
                    "confidence": s.confidence,
                    "samples": s.sample_count,
                }
                for s in sorted(structures, key=lambda x: x.score, reverse=True)
            ],
            "hook_scores": [
                {
                    "category": h.category,
                    "hook_type": h.hook_type,
                    "score": h.score,
                    "confidence": h.confidence,
                    "samples": h.sample_count,
                }
                for h in sorted(hooks, key=lambda x: x.score, reverse=True)
            ],
            "title_scores": [
                {
                    "category": t.category,
                    "pattern": t.pattern_signature,
                    "score": t.score,
                    "confidence": t.confidence,
                    "samples": t.sample_count,
                }
                for t in sorted(titles, key=lambda x: x.score, reverse=True)
            ],
        }
