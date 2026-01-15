"""
Normalized Performance Score (NPS) calculator.

NPS is a unified metric that combines multiple performance indicators
into a single score for attribution purposes.

Formula:
    NPS = w1 * retention_3s + w2 * avg_watch_ratio + w3 * engagement_rate + w4 * view_acceleration

All component values are normalized to 0-1 range before weighting.
Final NPS is on a 0-100 scale.
"""

import math
from dataclasses import dataclass
from typing import Optional, Dict, Any


@dataclass
class NPSWeights:
    """Configurable weights for NPS calculation."""

    retention_3s: float = 0.30
    avg_watch_ratio: float = 0.30
    engagement_rate: float = 0.20
    view_acceleration: float = 0.20

    def validate(self) -> bool:
        """Validate that weights sum to 1.0."""
        total = (
            self.retention_3s +
            self.avg_watch_ratio +
            self.engagement_rate +
            self.view_acceleration
        )
        return abs(total - 1.0) < 0.001

    @classmethod
    def from_config(cls, config: Optional[Dict[str, float]] = None) -> "NPSWeights":
        """Create weights from config dict."""
        if config is None:
            return cls()
        return cls(
            retention_3s=config.get("weight_retention_3s", 0.30),
            avg_watch_ratio=config.get("weight_avg_watch_ratio", 0.30),
            engagement_rate=config.get("weight_engagement_rate", 0.20),
            view_acceleration=config.get("weight_view_acceleration", 0.20),
        )


@dataclass
class NPSResult:
    """Container for NPS calculation results."""

    video_id: str
    nps_score: float  # 0-100 scale
    hours_since_upload: int

    # Normalized component scores (0-1)
    retention_3s_norm: float
    avg_watch_ratio_norm: float
    engagement_rate_norm: float
    view_acceleration_norm: float

    # Raw input values
    retention_3s_raw: Optional[float]
    avg_watch_ratio_raw: Optional[float]
    engagement_rate_raw: Optional[float]
    view_acceleration_raw: Optional[float]

    # Metadata
    is_complete: bool  # Whether all metrics were available
    missing_metrics: list


@dataclass
class PerformanceMetrics:
    """Input performance metrics for NPS calculation."""

    video_id: str
    hours_since_upload: int
    views: int

    # Core metrics (may be None if not available)
    retention_3s: Optional[float] = None  # 0-1, percentage retained at 3s
    avg_watch_ratio: Optional[float] = None  # 0-1, avg duration / total duration
    engagement_rate: Optional[float] = None  # (likes + comments) / views
    view_velocity: Optional[float] = None  # views per hour

    # For acceleration calculation
    early_velocity: Optional[float] = None  # VPH in first period
    late_velocity: Optional[float] = None  # VPH in later period


# Normalization reference values (expected typical maximums for Shorts)
DEFAULT_MAX_RETENTION_3S = 0.80  # 80% retention at 3s is excellent
DEFAULT_MAX_WATCH_RATIO = 0.70  # 70% avg watch is very good for Shorts
DEFAULT_MAX_ENGAGEMENT_RATE = 0.10  # 10% engagement is exceptional
DEFAULT_MAX_ACCELERATION = 3.0  # 3x velocity increase is strong acceleration


def compute_nps(
    metrics: PerformanceMetrics,
    weights: Optional[NPSWeights] = None,
    max_retention_3s: float = DEFAULT_MAX_RETENTION_3S,
    max_watch_ratio: float = DEFAULT_MAX_WATCH_RATIO,
    max_engagement_rate: float = DEFAULT_MAX_ENGAGEMENT_RATE,
    max_acceleration: float = DEFAULT_MAX_ACCELERATION,
) -> NPSResult:
    """
    Compute Normalized Performance Score from performance metrics.

    Args:
        metrics: Performance metrics for a video
        weights: Optional custom weights (uses defaults if None)
        max_retention_3s: Reference max for normalization
        max_watch_ratio: Reference max for normalization
        max_engagement_rate: Reference max for normalization
        max_acceleration: Reference max for normalization

    Returns:
        NPSResult with score and component breakdown
    """
    if weights is None:
        weights = NPSWeights()

    missing_metrics = []

    # Normalize retention_3s
    if metrics.retention_3s is not None:
        retention_3s_norm = soft_normalize(metrics.retention_3s, max_retention_3s)
    else:
        retention_3s_norm = 0.5  # Neutral default
        missing_metrics.append("retention_3s")

    # Normalize avg_watch_ratio
    if metrics.avg_watch_ratio is not None:
        avg_watch_ratio_norm = soft_normalize(metrics.avg_watch_ratio, max_watch_ratio)
    else:
        avg_watch_ratio_norm = 0.5  # Neutral default
        missing_metrics.append("avg_watch_ratio")

    # Normalize engagement_rate
    if metrics.engagement_rate is not None:
        engagement_rate_norm = soft_normalize(metrics.engagement_rate, max_engagement_rate)
    else:
        engagement_rate_norm = 0.5  # Neutral default
        missing_metrics.append("engagement_rate")

    # Calculate and normalize acceleration
    acceleration = calculate_view_acceleration(metrics)
    if acceleration is not None:
        view_acceleration_norm = soft_normalize(acceleration, max_acceleration)
    else:
        view_acceleration_norm = 0.5  # Neutral default
        missing_metrics.append("view_acceleration")

    # Calculate weighted NPS (0-100 scale)
    nps_score = 100 * (
        weights.retention_3s * retention_3s_norm +
        weights.avg_watch_ratio * avg_watch_ratio_norm +
        weights.engagement_rate * engagement_rate_norm +
        weights.view_acceleration * view_acceleration_norm
    )

    return NPSResult(
        video_id=metrics.video_id,
        nps_score=round(nps_score, 2),
        hours_since_upload=metrics.hours_since_upload,
        retention_3s_norm=round(retention_3s_norm, 4),
        avg_watch_ratio_norm=round(avg_watch_ratio_norm, 4),
        engagement_rate_norm=round(engagement_rate_norm, 4),
        view_acceleration_norm=round(view_acceleration_norm, 4),
        retention_3s_raw=metrics.retention_3s,
        avg_watch_ratio_raw=metrics.avg_watch_ratio,
        engagement_rate_raw=metrics.engagement_rate,
        view_acceleration_raw=acceleration,
        is_complete=len(missing_metrics) == 0,
        missing_metrics=missing_metrics,
    )


def soft_normalize(value: float, max_value: float) -> float:
    """
    Normalize a value to 0-1 range with soft cap.

    Uses tanh for smooth handling of values exceeding max.
    Prevents hard clipping while still penalizing extreme outliers less.

    Args:
        value: Raw value to normalize
        max_value: Expected maximum (maps to ~0.76 output)

    Returns:
        Normalized value between 0 and 1
    """
    if max_value <= 0:
        return 0.0
    if value < 0:
        return 0.0

    ratio = value / max_value
    return min(1.0, math.tanh(ratio))


def calculate_view_acceleration(metrics: PerformanceMetrics) -> Optional[float]:
    """
    Calculate view velocity acceleration.

    Acceleration > 1.0 means the video is gaining momentum.
    Acceleration < 1.0 means growth is slowing.

    Args:
        metrics: Performance metrics with velocity data

    Returns:
        Acceleration ratio or None if insufficient data
    """
    # If we have explicit early/late velocity, use those
    if metrics.early_velocity is not None and metrics.late_velocity is not None:
        if metrics.early_velocity > 0:
            return metrics.late_velocity / metrics.early_velocity
        return 1.0

    # Otherwise, try to estimate from current velocity
    # This is a fallback when we don't have period-specific data
    if metrics.view_velocity is not None and metrics.hours_since_upload > 0:
        # Compare current velocity to expected decay
        # Shorts typically lose 50% velocity per 24h
        expected_decay = 0.5 ** (metrics.hours_since_upload / 24)
        baseline_velocity = metrics.views / max(1, metrics.hours_since_upload)

        if baseline_velocity > 0:
            # If current velocity exceeds decayed baseline, it's accelerating
            actual_ratio = metrics.view_velocity / baseline_velocity
            expected_ratio = expected_decay
            return actual_ratio / expected_ratio if expected_ratio > 0 else 1.0

    return None


def get_nps_interpretation(nps_score: float) -> str:
    """
    Get human-readable interpretation of NPS.

    Args:
        nps_score: NPS score (0-100)

    Returns:
        Interpretation string
    """
    if nps_score >= 80:
        return "Exceptional performance - high attribution weight"
    elif nps_score >= 65:
        return "Strong performance - above average attribution"
    elif nps_score >= 50:
        return "Average performance - neutral attribution"
    elif nps_score >= 35:
        return "Below average - minor negative attribution"
    else:
        return "Poor performance - negative attribution weight"


def compute_nps_from_snapshot(
    video_id: str,
    snapshot: Dict[str, Any],
    weights: Optional[NPSWeights] = None,
) -> NPSResult:
    """
    Convenience function to compute NPS from a snapshot dict.

    Args:
        video_id: Video ID
        snapshot: Dict with snapshot data
        weights: Optional custom weights

    Returns:
        NPSResult
    """
    metrics = PerformanceMetrics(
        video_id=video_id,
        hours_since_upload=snapshot.get("hours_since_upload", 0),
        views=snapshot.get("views", 0),
        retention_3s=snapshot.get("retention_3s"),
        avg_watch_ratio=snapshot.get("avg_watch_ratio"),
        engagement_rate=snapshot.get("engagement_rate"),
        view_velocity=snapshot.get("view_velocity"),
    )
    return compute_nps(metrics, weights)
