"""
Viral probability scoring algorithm.
Produces a 0-100 score representing the likelihood of a video going viral.

Extracted from: src/analyzers/viral_scorer.py
"""

import math
from dataclasses import dataclass
from typing import Optional

from youtube_ai_factory.core.score_engine.base_metrics import GrowthMetrics


@dataclass
class ViralScore:
    """Container for viral score breakdown."""

    video_id: str
    total_score: float
    growth_speed_score: float
    acceleration_score: float
    engagement_score: float
    retention_score: float
    metrics: GrowthMetrics


# Score weights
WEIGHT_GROWTH_SPEED = 0.35
WEIGHT_ACCELERATION = 0.25
WEIGHT_ENGAGEMENT = 0.20
WEIGHT_RETENTION = 0.20


def compute_score(
    metrics: GrowthMetrics,
    max_vph: float,
    max_accel: float,
    max_engagement: float,
) -> ViralScore:
    """
    Compute viral score from growth metrics.

    Args:
        metrics: Calculated growth metrics
        max_vph: Maximum views per hour for normalization
        max_accel: Maximum acceleration ratio for normalization
        max_engagement: Maximum engagement rate for normalization

    Returns:
        ViralScore with component breakdown
    """
    # Normalize each component to 0-1 range
    growth_speed_norm = normalize(
        metrics.views_per_hour,
        max_vph,
    )

    acceleration_norm = normalize(
        metrics.acceleration_ratio,
        max_accel,
    )

    engagement_norm = normalize(
        metrics.engagement_rate,
        max_engagement,
    )

    # Retention proxy - fixed at 0.5 for Phase 1
    # Will be replaced with actual retention data in Phase 2
    retention_norm = 0.5

    # Calculate weighted total
    total_score = 100 * (
        WEIGHT_GROWTH_SPEED * growth_speed_norm +
        WEIGHT_ACCELERATION * acceleration_norm +
        WEIGHT_ENGAGEMENT * engagement_norm +
        WEIGHT_RETENTION * retention_norm
    )

    # Convert normalized scores to 0-100 for display
    return ViralScore(
        video_id=metrics.video_id,
        total_score=round(total_score, 2),
        growth_speed_score=round(growth_speed_norm * 100, 2),
        acceleration_score=round(acceleration_norm * 100, 2),
        engagement_score=round(engagement_norm * 100, 2),
        retention_score=round(retention_norm * 100, 2),
        metrics=metrics,
    )


def normalize(value: float, max_value: float) -> float:
    """
    Normalize a value to 0-1 range with soft cap.

    Uses a sigmoid-like function to handle values above max
    without hard clipping.

    Args:
        value: Raw value
        max_value: Expected maximum (100% score)

    Returns:
        Normalized value between 0 and 1
    """
    if max_value <= 0:
        return 0.0

    ratio = value / max_value

    # Soft cap using tanh for smoother handling of outliers
    return min(1.0, math.tanh(ratio))


def get_score_interpretation(score: float) -> str:
    """
    Get human-readable interpretation of viral score.

    Args:
        score: Viral probability score (0-100)

    Returns:
        Score interpretation string
    """
    if score >= 80:
        return "High viral probability"
    elif score >= 60:
        return "Strong growth candidate"
    elif score >= 40:
        return "Moderate / watchlist"
    else:
        return "Low priority"
