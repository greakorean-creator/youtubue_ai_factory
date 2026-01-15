"""
Reliability and Confidence Scoring.

Calculates confidence levels for attribution scores based on:
- Sample size (more samples = higher confidence)
- Recency (recent data = higher confidence)
- Consistency (low variance = higher confidence)

Confidence is used to weight scores in selection and to determine
when autonomous updates are safe vs. requiring human review.
"""

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional, List, Tuple


@dataclass
class ConfidenceFactors:
    """Breakdown of factors contributing to confidence."""

    sample_factor: float  # 0-1 based on sample count
    recency_factor: float  # 0-1 based on freshness
    consistency_factor: float  # 0-1 based on variance
    combined_confidence: float  # Weighted combination


@dataclass
class ReliabilityConfig:
    """Configuration for reliability calculations."""

    # Sample size thresholds
    min_samples_for_confidence: int = 5
    samples_for_full_confidence: int = 30

    # Recency parameters
    recency_half_life_days: int = 14  # Days for 50% recency decay

    # Consistency parameters
    max_acceptable_std: float = 20.0  # Std above this = 0 consistency

    # Factor weights (should sum to 1.0)
    weight_sample: float = 0.40
    weight_recency: float = 0.35
    weight_consistency: float = 0.25


def calculate_sample_confidence(
    sample_count: int,
    min_samples: int = 5,
    full_samples: int = 30,
) -> float:
    """
    Calculate confidence based on sample size.

    Uses a logarithmic curve that:
    - Returns 0 below minimum threshold
    - Rises quickly with initial samples
    - Asymptotes toward 1.0 with more samples

    Args:
        sample_count: Number of samples
        min_samples: Minimum samples for any confidence
        full_samples: Samples needed for ~95% confidence

    Returns:
        Confidence factor 0-1
    """
    if sample_count < min_samples:
        return 0.0

    # Logarithmic growth
    # Formula: confidence = log(n) / log(full) where n is effective count
    effective_count = sample_count - min_samples + 1
    target_count = full_samples - min_samples + 1

    confidence = math.log(effective_count + 1) / math.log(target_count + 1)

    return min(1.0, confidence)


def calculate_recency_confidence(
    last_updated: datetime,
    now: Optional[datetime] = None,
    half_life_days: int = 14,
) -> float:
    """
    Calculate confidence based on data freshness.

    Uses exponential decay:
    - Recent updates = high confidence
    - Old updates = low confidence (may be outdated)

    Args:
        last_updated: When the score was last updated
        now: Current time (defaults to utcnow)
        half_life_days: Days for 50% confidence decay

    Returns:
        Confidence factor 0-1
    """
    if now is None:
        now = datetime.utcnow()

    days_old = (now - last_updated).total_seconds() / 86400

    if days_old <= 0:
        return 1.0

    # Exponential decay: 0.5 ^ (days / half_life)
    decay = 0.5 ** (days_old / half_life_days)

    return decay


def calculate_consistency_confidence(
    scores: List[float],
    max_std: float = 20.0,
) -> float:
    """
    Calculate confidence based on score consistency.

    High variance = low confidence (pattern may be unreliable)
    Low variance = high confidence (pattern is consistent)

    Args:
        scores: List of recent scores/credits
        max_std: Standard deviation at which confidence = 0

    Returns:
        Confidence factor 0-1
    """
    if len(scores) < 2:
        return 0.5  # Neutral if insufficient data

    mean = sum(scores) / len(scores)
    variance = sum((s - mean) ** 2 for s in scores) / len(scores)
    std = math.sqrt(variance)

    if std >= max_std:
        return 0.0

    # Linear decrease from 1.0 to 0.0 as std increases
    confidence = 1.0 - (std / max_std)

    return max(0.0, confidence)


def calculate_combined_confidence(
    sample_count: int,
    last_updated: datetime,
    recent_scores: Optional[List[float]] = None,
    config: Optional[ReliabilityConfig] = None,
) -> ConfidenceFactors:
    """
    Calculate combined confidence from all factors.

    Args:
        sample_count: Number of samples
        last_updated: When last updated
        recent_scores: Recent score values for consistency check
        config: Optional configuration

    Returns:
        ConfidenceFactors with breakdown
    """
    if config is None:
        config = ReliabilityConfig()

    # Calculate individual factors
    sample_factor = calculate_sample_confidence(
        sample_count,
        config.min_samples_for_confidence,
        config.samples_for_full_confidence,
    )

    recency_factor = calculate_recency_confidence(
        last_updated,
        half_life_days=config.recency_half_life_days,
    )

    if recent_scores and len(recent_scores) >= 2:
        consistency_factor = calculate_consistency_confidence(
            recent_scores,
            config.max_acceptable_std,
        )
    else:
        consistency_factor = 0.5  # Neutral

    # Weighted combination
    combined = (
        config.weight_sample * sample_factor +
        config.weight_recency * recency_factor +
        config.weight_consistency * consistency_factor
    )

    return ConfidenceFactors(
        sample_factor=round(sample_factor, 4),
        recency_factor=round(recency_factor, 4),
        consistency_factor=round(consistency_factor, 4),
        combined_confidence=round(combined, 4),
    )


def get_confidence_level(confidence: float) -> str:
    """
    Get human-readable confidence level.

    Args:
        confidence: Combined confidence 0-1

    Returns:
        Level string
    """
    if confidence >= 0.8:
        return "high"
    elif confidence >= 0.5:
        return "medium"
    elif confidence >= 0.2:
        return "low"
    else:
        return "insufficient"


def should_allow_autonomous_update(
    confidence: float,
    score_change: float,
    threshold_confidence: float = 0.5,
    threshold_change: float = 15.0,
) -> Tuple[bool, str]:
    """
    Determine if an autonomous score update should be allowed.

    Autonomous updates are allowed when:
    - Confidence is above threshold
    - Score change is within acceptable range

    Large changes with low confidence require human review.

    Args:
        confidence: Current confidence level
        score_change: Proposed score change
        threshold_confidence: Minimum confidence for autonomy
        threshold_change: Maximum change for autonomy

    Returns:
        Tuple of (allowed, reason)
    """
    abs_change = abs(score_change)

    if confidence >= threshold_confidence:
        if abs_change <= threshold_change:
            return True, "High confidence, moderate change"
        else:
            return False, f"Change {abs_change:.1f} exceeds threshold {threshold_change}"
    else:
        if abs_change <= threshold_change / 2:
            # Allow small changes even with lower confidence
            return True, "Small change, acceptable risk"
        else:
            return False, f"Confidence {confidence:.2f} below threshold {threshold_confidence}"


def calculate_selection_weight(
    score: float,
    confidence: float,
    neutral_score: float = 50.0,
) -> float:
    """
    Calculate final selection weight combining score and confidence.

    Low confidence scores are pulled toward neutral (50).
    High confidence scores retain their full value.

    Formula:
        weight = neutral + confidence * (score - neutral)

    Args:
        score: Raw score 0-100
        confidence: Confidence level 0-1
        neutral_score: Neutral/baseline score

    Returns:
        Weighted score for selection
    """
    # Blend toward neutral based on confidence
    weighted = neutral_score + confidence * (score - neutral_score)

    return round(weighted, 4)


def aggregate_entity_reliability(
    entities: List[dict],
) -> dict:
    """
    Aggregate reliability metrics across multiple entities.

    Useful for dashboard views showing overall system reliability.

    Args:
        entities: List of dicts with sample_count, last_updated, confidence

    Returns:
        Aggregated metrics dict
    """
    if not entities:
        return {
            "total_entities": 0,
            "avg_confidence": 0.0,
            "high_confidence_count": 0,
            "low_confidence_count": 0,
            "stale_count": 0,
        }

    confidences = [e.get("confidence", 0.0) for e in entities]
    sample_counts = [e.get("sample_count", 0) for e in entities]

    now = datetime.utcnow()
    stale_threshold = now - timedelta(days=30)

    stale_count = sum(
        1 for e in entities
        if e.get("last_updated") and e["last_updated"] < stale_threshold
    )

    return {
        "total_entities": len(entities),
        "avg_confidence": round(sum(confidences) / len(confidences), 4),
        "high_confidence_count": sum(1 for c in confidences if c >= 0.8),
        "low_confidence_count": sum(1 for c in confidences if c < 0.2),
        "stale_count": stale_count,
        "total_samples": sum(sample_counts),
        "avg_samples": round(sum(sample_counts) / len(sample_counts), 1),
    }


def estimate_samples_needed(
    current_confidence: float,
    current_samples: int,
    target_confidence: float = 0.8,
    config: Optional[ReliabilityConfig] = None,
) -> int:
    """
    Estimate samples needed to reach target confidence.

    Args:
        current_confidence: Current confidence level
        current_samples: Current sample count
        target_confidence: Target confidence to reach
        config: Optional configuration

    Returns:
        Estimated additional samples needed
    """
    if config is None:
        config = ReliabilityConfig()

    if current_confidence >= target_confidence:
        return 0

    # Solve for n in: log(n) / log(full) = target_confidence
    # n = exp(target_confidence * log(full))
    full_samples = config.samples_for_full_confidence - config.min_samples_for_confidence + 1
    target_effective = math.exp(target_confidence * math.log(full_samples + 1)) - 1
    target_count = target_effective + config.min_samples_for_confidence - 1

    additional_needed = max(0, int(target_count) - current_samples)

    return additional_needed
