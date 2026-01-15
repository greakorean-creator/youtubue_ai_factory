"""
Viral Scorer - Calculates viral potential scores for videos.
"""

import os
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass

from src.database.connection import get_db_session
from src.database.models import Video, VideoSnapshot, TrendingCandidate
from src.analyzers.growth_calculator import GrowthCalculator


@dataclass
class ViralScore:
    """Viral score breakdown for a video."""
    video_id: str
    total_score: float  # 0-100
    growth_speed_score: float  # 0-100
    acceleration_score: float  # 0-100
    engagement_score: float  # 0-100
    retention_score: float  # 0-100 (estimated from engagement)


class ViralScorer:
    """Calculates viral potential scores."""

    # Normalization constants (from environment or defaults)
    MAX_VIEWS_PER_HOUR = float(os.environ.get("MAX_VIEWS_PER_HOUR", 10000))
    MAX_ACCELERATION_RATIO = float(os.environ.get("MAX_ACCELERATION_RATIO", 5.0))
    MAX_ENGAGEMENT_RATE = float(os.environ.get("MAX_ENGAGEMENT_RATE", 0.15))

    # Score weights
    WEIGHT_GROWTH = 0.35
    WEIGHT_ACCELERATION = 0.25
    WEIGHT_ENGAGEMENT = 0.25
    WEIGHT_RETENTION = 0.15

    def __init__(self):
        """Initialize with growth calculator."""
        self.growth_calc = GrowthCalculator()

    def evaluate_batch(
        self,
        video_ids: List[str],
        store: bool = True,
    ) -> List[ViralScore]:
        """
        Evaluate viral scores for a batch of videos.

        Args:
            video_ids: List of video IDs to evaluate
            store: Whether to store results in database

        Returns:
            List of ViralScore objects
        """
        scores = []

        for video_id in video_ids:
            score = self.evaluate(video_id)
            if score:
                scores.append(score)
                if store:
                    self._store_score(score)

        return scores

    def evaluate(self, video_id: str) -> Optional[ViralScore]:
        """Calculate viral score for a single video."""
        metrics = self.growth_calc.calculate_growth(video_id)

        if not metrics:
            return None

        # Growth speed score (0-100)
        growth_speed_score = min(100, (
            metrics.views_per_hour / self.MAX_VIEWS_PER_HOUR
        ) * 100)

        # Acceleration score (0-100)
        # Positive acceleration is good, negative is bad
        acceleration_normalized = (metrics.acceleration + 1) / 2  # -1 to 1 -> 0 to 1
        acceleration_score = min(100, max(0, acceleration_normalized * 100))

        # Engagement score (0-100)
        engagement_score = min(100, (
            metrics.engagement_rate / self.MAX_ENGAGEMENT_RATE
        ) * 100)

        # Retention score (estimated from engagement + growth)
        # Higher engagement with sustained growth suggests good retention
        retention_estimate = (engagement_score * 0.6 + growth_speed_score * 0.4)
        retention_score = min(100, retention_estimate)

        # Total weighted score
        total_score = (
            growth_speed_score * self.WEIGHT_GROWTH +
            acceleration_score * self.WEIGHT_ACCELERATION +
            engagement_score * self.WEIGHT_ENGAGEMENT +
            retention_score * self.WEIGHT_RETENTION
        )

        return ViralScore(
            video_id=video_id,
            total_score=round(total_score, 2),
            growth_speed_score=round(growth_speed_score, 2),
            acceleration_score=round(acceleration_score, 2),
            engagement_score=round(engagement_score, 2),
            retention_score=round(retention_score, 2),
        )

    def _store_score(self, score: ViralScore) -> None:
        """Store viral score in database."""
        with get_db_session() as session:
            # Check for existing entry
            existing = (
                session.query(TrendingCandidate)
                .filter(TrendingCandidate.video_id == score.video_id)
                .first()
            )

            if existing:
                existing.viral_score = score.total_score
                existing.growth_speed_score = score.growth_speed_score
                existing.acceleration_score = score.acceleration_score
                existing.engagement_score = score.engagement_score
                existing.retention_score = score.retention_score
                existing.evaluated_at = datetime.utcnow()
            else:
                candidate = TrendingCandidate(
                    video_id=score.video_id,
                    viral_score=score.total_score,
                    growth_speed_score=score.growth_speed_score,
                    acceleration_score=score.acceleration_score,
                    engagement_score=score.engagement_score,
                    retention_score=score.retention_score,
                )
                session.add(candidate)

            session.commit()

    def get_top_candidates(
        self,
        category: Optional[str] = None,
        min_score: float = 40.0,
        limit: int = 50,
    ) -> List[Dict]:
        """
        Get top viral candidates from database.

        Args:
            category: Optional category filter
            min_score: Minimum viral score threshold
            limit: Maximum results

        Returns:
            List of candidate dicts with video info
        """
        with get_db_session() as session:
            query = (
                session.query(TrendingCandidate, Video)
                .join(Video, TrendingCandidate.video_id == Video.video_id)
                .filter(TrendingCandidate.viral_score >= min_score)
            )

            if category:
                query = query.filter(Video.category == category)

            query = (
                query.order_by(TrendingCandidate.viral_score.desc())
                .limit(limit)
            )

            results = query.all()

        return [
            {
                "video_id": candidate.video_id,
                "title": video.title,
                "category": video.category,
                "channel_title": video.channel_title,
                "viral_score": candidate.viral_score,
                "growth_speed_score": candidate.growth_speed_score,
                "acceleration_score": candidate.acceleration_score,
                "engagement_score": candidate.engagement_score,
                "retention_score": candidate.retention_score,
                "evaluated_at": candidate.evaluated_at,
            }
            for candidate, video in results
        ]
