"""
Growth metrics calculation for videos.
Computes views per hour, acceleration, and engagement metrics.

Extracted from: src/analyzers/growth_calculator.py
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional


@dataclass
class GrowthMetrics:
    """Container for calculated growth metrics."""

    video_id: str
    initial_views: int
    current_views: int
    views_per_hour: float
    views_after_6h: Optional[int]
    views_after_24h: Optional[int]
    acceleration_ratio: float
    engagement_rate: float
    like_count: int
    comment_count: int
    hours_since_publish: float
    snapshot_count: int


def compute_metrics(video, snapshots) -> GrowthMetrics:
    """
    Compute metrics from video and snapshots.

    Args:
        video: Video model instance
        snapshots: List of snapshots ordered by time

    Returns:
        Computed GrowthMetrics
    """
    first_snapshot = snapshots[0]
    latest_snapshot = snapshots[-1]

    # Calculate hours since publish
    publish_time = video.published_at
    if publish_time.tzinfo is None:
        # Assume UTC if no timezone
        from datetime import timezone
        publish_time = publish_time.replace(tzinfo=timezone.utc)

    latest_time = latest_snapshot.snapshot_at
    if latest_time.tzinfo is None:
        from datetime import timezone
        latest_time = latest_time.replace(tzinfo=timezone.utc)

    hours_since_publish = max(
        0.1,  # Avoid division by zero
        (latest_time - publish_time).total_seconds() / 3600,
    )

    # Views per hour
    current_views = latest_snapshot.view_count
    views_per_hour = current_views / hours_since_publish

    # Find views at 6h and 24h marks (approximate from snapshots)
    views_at_6h = get_views_at_hour(snapshots, publish_time, 6)
    views_at_24h = get_views_at_hour(snapshots, publish_time, 24)

    # Calculate acceleration ratio
    acceleration_ratio = calculate_acceleration(
        first_snapshot.view_count,
        views_at_6h,
        views_at_24h,
        current_views,
    )

    # Engagement rate
    total_engagement = latest_snapshot.like_count + latest_snapshot.comment_count
    engagement_rate = total_engagement / max(1, current_views)

    return GrowthMetrics(
        video_id=video.video_id,
        initial_views=first_snapshot.view_count,
        current_views=current_views,
        views_per_hour=views_per_hour,
        views_after_6h=views_at_6h,
        views_after_24h=views_at_24h,
        acceleration_ratio=acceleration_ratio,
        engagement_rate=engagement_rate,
        like_count=latest_snapshot.like_count,
        comment_count=latest_snapshot.comment_count,
        hours_since_publish=hours_since_publish,
        snapshot_count=len(snapshots),
    )


def get_views_at_hour(snapshots, publish_time: datetime, target_hour: int) -> Optional[int]:
    """
    Get view count at approximately the target hour after publish.

    Args:
        snapshots: List of snapshots
        publish_time: Video publish time
        target_hour: Target hours after publish

    Returns:
        View count at target hour or None
    """
    target_time = publish_time + timedelta(hours=target_hour)

    # Find closest snapshot to target time
    closest_snapshot = None
    min_diff = float("inf")

    for snapshot in snapshots:
        snapshot_time = snapshot.snapshot_at
        if snapshot_time.tzinfo is None:
            from datetime import timezone
            snapshot_time = snapshot_time.replace(tzinfo=timezone.utc)

        diff = abs((snapshot_time - target_time).total_seconds())
        if diff < min_diff:
            min_diff = diff
            closest_snapshot = snapshot

    # Only use if within 2 hours of target
    if closest_snapshot and min_diff < 7200:
        return closest_snapshot.view_count

    return None


def calculate_acceleration(
    initial_views: int,
    views_6h: Optional[int],
    views_24h: Optional[int],
    current_views: int,
) -> float:
    """
    Calculate acceleration ratio (growth speed increase over time).

    The acceleration ratio measures how much faster the video is growing
    compared to its initial growth rate.

    Args:
        initial_views: Views at first snapshot
        views_6h: Views at 6 hours
        views_24h: Views at 24 hours
        current_views: Current view count

    Returns:
        Acceleration ratio (1.0 = steady growth, >1.0 = accelerating)
    """
    if views_6h is None or views_24h is None:
        # Fall back to simple ratio if we don't have enough data
        if initial_views > 0:
            return current_views / initial_views
        return 1.0

    # Early growth rate (0-6h)
    early_growth = views_6h - initial_views

    # Late growth rate (6h-24h)
    late_growth = views_24h - views_6h

    # Acceleration = late growth / early growth
    if early_growth > 0:
        # Normalize to per-hour rates
        early_rate = early_growth / 6  # views per hour in first 6h
        late_rate = late_growth / 18   # views per hour in 6h-24h

        if early_rate > 0:
            return late_rate / early_rate

    return 1.0
