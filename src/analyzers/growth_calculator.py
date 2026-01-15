"""
Growth Calculator - Analyzes video growth patterns from snapshots.
"""

from datetime import datetime, timedelta
from typing import Dict, List, Optional
from dataclasses import dataclass

from sqlalchemy import func

from src.database.connection import get_db_session
from src.database.models import Video, VideoSnapshot


@dataclass
class GrowthMetrics:
    """Growth metrics for a video."""
    video_id: str
    views_per_hour: float
    growth_rate: float  # % growth between snapshots
    acceleration: float  # Change in growth rate
    engagement_rate: float  # (likes + comments) / views
    hours_since_publish: float


class GrowthCalculator:
    """Calculates growth metrics from video snapshots."""

    def get_top_growing_videos(
        self,
        category: Optional[str] = None,
        limit: int = 100,
        min_snapshots: int = 2,
        max_age_hours: int = 72,
    ) -> List[str]:
        """
        Get video IDs with highest growth potential.

        Args:
            category: Filter by category
            limit: Maximum videos to return
            min_snapshots: Minimum snapshots required
            max_age_hours: Only consider videos published recently

        Returns:
            List of video IDs sorted by growth potential
        """
        cutoff = datetime.utcnow() - timedelta(hours=max_age_hours)

        with get_db_session() as session:
            # Get videos with enough snapshots
            query = (
                session.query(
                    Video.video_id,
                    func.count(VideoSnapshot.id).label("snapshot_count"),
                )
                .join(VideoSnapshot, Video.video_id == VideoSnapshot.video_id)
                .filter(Video.published_at >= cutoff)
            )

            if category:
                query = query.filter(Video.category == category)

            query = (
                query.group_by(Video.video_id)
                .having(func.count(VideoSnapshot.id) >= min_snapshots)
            )

            candidates = query.all()

        # Calculate growth scores for each
        growth_scores = []
        for video_id, _ in candidates:
            metrics = self.calculate_growth(video_id)
            if metrics:
                # Score = views_per_hour * (1 + acceleration) * engagement
                score = (
                    metrics.views_per_hour
                    * (1 + max(0, metrics.acceleration))
                    * (1 + metrics.engagement_rate * 10)
                )
                growth_scores.append((video_id, score))

        # Sort by score descending
        growth_scores.sort(key=lambda x: x[1], reverse=True)

        return [vid for vid, _ in growth_scores[:limit]]

    def calculate_growth(self, video_id: str) -> Optional[GrowthMetrics]:
        """Calculate growth metrics for a video."""
        with get_db_session() as session:
            video = (
                session.query(Video)
                .filter(Video.video_id == video_id)
                .first()
            )

            if not video:
                return None

            snapshots = (
                session.query(VideoSnapshot)
                .filter(VideoSnapshot.video_id == video_id)
                .order_by(VideoSnapshot.snapshot_at.asc())
                .all()
            )

            if len(snapshots) < 1:
                return None

            # Get latest snapshot
            latest = snapshots[-1]
            hours_since_publish = (
                (datetime.utcnow() - video.published_at).total_seconds() / 3600
            )

            # Views per hour
            views_per_hour = (
                latest.view_count / max(1, hours_since_publish)
            )

            # Growth rate between snapshots
            if len(snapshots) >= 2:
                prev = snapshots[-2]
                time_diff = (
                    (latest.snapshot_at - prev.snapshot_at).total_seconds() / 3600
                )
                if time_diff > 0 and prev.view_count > 0:
                    view_growth = latest.view_count - prev.view_count
                    growth_rate = view_growth / prev.view_count
                else:
                    growth_rate = 0.0
            else:
                growth_rate = 0.0

            # Acceleration (change in growth rate)
            if len(snapshots) >= 3:
                prev_prev = snapshots[-3]
                prev = snapshots[-2]

                time_diff1 = (
                    (prev.snapshot_at - prev_prev.snapshot_at).total_seconds() / 3600
                )
                time_diff2 = (
                    (latest.snapshot_at - prev.snapshot_at).total_seconds() / 3600
                )

                if time_diff1 > 0 and time_diff2 > 0 and prev_prev.view_count > 0:
                    rate1 = (prev.view_count - prev_prev.view_count) / prev_prev.view_count
                    rate2 = growth_rate
                    acceleration = rate2 - rate1
                else:
                    acceleration = 0.0
            else:
                acceleration = 0.0

            # Engagement rate
            if latest.view_count > 0:
                engagement_rate = (
                    (latest.like_count + latest.comment_count) / latest.view_count
                )
            else:
                engagement_rate = 0.0

            return GrowthMetrics(
                video_id=video_id,
                views_per_hour=views_per_hour,
                growth_rate=growth_rate,
                acceleration=acceleration,
                engagement_rate=engagement_rate,
                hours_since_publish=hours_since_publish,
            )

    def get_category_stats(self, category: str) -> Dict:
        """Get aggregate growth stats for a category."""
        with get_db_session() as session:
            videos = (
                session.query(Video.video_id)
                .filter(Video.category == category)
                .all()
            )

        if not videos:
            return {}

        metrics_list = []
        for (video_id,) in videos:
            metrics = self.calculate_growth(video_id)
            if metrics:
                metrics_list.append(metrics)

        if not metrics_list:
            return {}

        return {
            "total_videos": len(metrics_list),
            "avg_views_per_hour": sum(m.views_per_hour for m in metrics_list) / len(metrics_list),
            "avg_growth_rate": sum(m.growth_rate for m in metrics_list) / len(metrics_list),
            "avg_engagement_rate": sum(m.engagement_rate for m in metrics_list) / len(metrics_list),
            "top_performers": sorted(
                metrics_list, key=lambda m: m.views_per_hour, reverse=True
            )[:5],
        }
