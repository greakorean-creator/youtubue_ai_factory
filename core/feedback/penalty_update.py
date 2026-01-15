"""
Penalty Update Module.

Phase 4.5: EMA-based penalty accumulation with confidence-aware scaling.
Hard caps prevent runaway penalties.

Key Features:
- EMA smoothing prevents oscillation from single failures
- Confidence-aware scaling reduces impact of uncertain attributions
- Hard caps prevent any entity from being unfairly penalized
- Decay mechanism allows entities to recover over time
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from youtube_ai_factory.core.feedback.failure_attribution import FailureBlame


@dataclass
class PenaltyConfig:
    """Configuration for penalty updates."""

    # Minimum samples before penalty is meaningful
    min_samples: int = 5

    # Maximum penalty change per update (prevents wild swings)
    max_penalty_per_update: float = 0.05

    # EMA alpha (learning rate) - lower = more smoothing
    ema_alpha: float = 0.1

    # Maximum total penalty (hard cap)
    max_total_penalty: float = 1.0

    # Decay settings
    decay_start_days: int = 14  # Start decay after 14 days
    decay_rate_per_day: float = 0.02  # 2% decay per day

    @classmethod
    def from_config(cls, config: Optional[Dict[str, Any]] = None) -> "PenaltyConfig":
        """Create from config dict."""
        if config is None:
            return cls()
        return cls(
            min_samples=config.get("min_failure_samples", 5),
            max_penalty_per_update=config.get("max_penalty_per_update", 0.05),
            ema_alpha=config.get("penalty_ema_alpha", 0.1),
            max_total_penalty=config.get("max_total_penalty", 1.0),
            decay_start_days=config.get("penalty_decay_start_days", 14),
            decay_rate_per_day=config.get("penalty_decay_rate_per_day", 0.02),
        )


@dataclass
class PenaltyUpdate:
    """Result of a penalty update operation."""

    entity_type: str  # "structure", "hook", or "title"
    entity_key: str
    category: str

    # Before/after
    old_penalty: float
    new_penalty: float
    delta: float

    # EMA values
    old_ema: float
    new_ema: float

    # Metadata
    sample_count: int
    was_capped: bool
    cap_reason: Optional[str]


def update_penalty_score(
    current_penalty: float,
    current_ema: float,
    new_penalty: float,
    sample_count: int,
    confidence: float = 1.0,
    config: Optional[PenaltyConfig] = None,
) -> Tuple[float, float, bool, Optional[str]]:
    """
    Update penalty score with EMA smoothing and caps.

    Args:
        current_penalty: Current accumulated penalty
        current_ema: Current EMA penalty
        new_penalty: New penalty to add
        sample_count: Number of samples so far
        confidence: Confidence in the new penalty (scales impact)
        config: Penalty configuration

    Returns:
        Tuple of (new_penalty, new_ema, was_capped, cap_reason)
    """
    if config is None:
        config = PenaltyConfig()

    # Scale penalty by confidence
    scaled_penalty = new_penalty * confidence

    # Cap the update amount
    was_capped = False
    cap_reason = None

    if scaled_penalty > config.max_penalty_per_update:
        scaled_penalty = config.max_penalty_per_update
        was_capped = True
        cap_reason = f"Penalty capped at max per-update limit ({config.max_penalty_per_update})"

    # Apply EMA update
    new_ema = apply_penalty_ema(current_ema, scaled_penalty, sample_count, config.ema_alpha)

    # Update total penalty (accumulate)
    new_total = current_penalty + scaled_penalty

    # Cap total penalty
    if new_total > config.max_total_penalty:
        new_total = config.max_total_penalty
        was_capped = True
        cap_reason = f"Total penalty capped at maximum ({config.max_total_penalty})"

    return new_total, new_ema, was_capped, cap_reason


def apply_penalty_ema(
    current_ema: float,
    new_value: float,
    sample_count: int,
    alpha: float = 0.1,
) -> float:
    """
    Apply Exponential Moving Average to penalty.

    EMA provides smooth updates that:
    - Weight recent failures more heavily
    - Gradually forget old failures
    - Prevent oscillation from single failures

    Args:
        current_ema: Current EMA value
        new_value: New penalty value
        sample_count: Number of samples
        alpha: EMA learning rate

    Returns:
        Updated EMA value
    """
    # For first few samples, use higher alpha to establish baseline
    effective_alpha = min(0.5, alpha * (1 + 3 / (sample_count + 1)))

    # EMA formula: new = old * (1 - alpha) + new_value * alpha
    new_ema = current_ema * (1 - effective_alpha) + new_value * effective_alpha

    return round(new_ema, 6)


def apply_penalty_decay(
    current_penalty: float,
    days_since_last_failure: int,
    config: Optional[PenaltyConfig] = None,
) -> Tuple[float, float]:
    """
    Apply decay to penalties that haven't seen recent failures.

    Entities can recover from past failures if they perform better.

    Args:
        current_penalty: Current penalty score
        days_since_last_failure: Days since last failure
        config: Penalty configuration

    Returns:
        Tuple of (decayed_penalty, decay_amount)
    """
    if config is None:
        config = PenaltyConfig()

    if days_since_last_failure < config.decay_start_days:
        return current_penalty, 0.0

    # Calculate decay
    decay_days = days_since_last_failure - config.decay_start_days
    decay_factor = decay_days * config.decay_rate_per_day

    # Apply decay (exponential decay toward 0)
    decay_amount = current_penalty * min(1.0, decay_factor)
    new_penalty = max(0.0, current_penalty - decay_amount)

    return round(new_penalty, 6), round(decay_amount, 6)


def get_penalty_for_entity(
    category: str,
    entity_type: str,
    entity_key: str,
    penalty_scores: Dict[str, Any],
) -> Tuple[float, float, int]:
    """
    Get current penalty for an entity.

    Args:
        category: Content category
        entity_type: "structure", "hook", or "title"
        entity_key: Entity identifier
        penalty_scores: Dict of penalty score data

    Returns:
        Tuple of (penalty_score, ema_penalty, sample_count)
    """
    key = f"{category}:{entity_type}:{entity_key}"

    if key in penalty_scores:
        data = penalty_scores[key]
        return (
            data.get("penalty_score", 0.0),
            data.get("ema_penalty", 0.0),
            data.get("sample_count", 0),
        )

    return 0.0, 0.0, 0


def batch_update_penalties(
    blame_results: List[FailureBlame],
    current_penalties: Dict[str, Dict[str, Any]],
    config: Optional[PenaltyConfig] = None,
) -> List[PenaltyUpdate]:
    """
    Batch update penalties from multiple failure attributions.

    Args:
        blame_results: List of FailureBlame objects
        current_penalties: Current penalty scores by entity key
        config: Penalty configuration

    Returns:
        List of PenaltyUpdate objects
    """
    if config is None:
        config = PenaltyConfig()

    updates = []

    # Group penalties by entity
    entity_penalties: Dict[str, List[Tuple[float, float]]] = {}

    for blame in blame_results:
        # Structure
        struct_key = f"{blame.category}:structure:{blame.structure_template}"
        if struct_key not in entity_penalties:
            entity_penalties[struct_key] = []
        entity_penalties[struct_key].append((blame.structure_penalty, blame.confidence))

        # Hook
        hook_key = f"{blame.category}:hook:{blame.hook_type}"
        if hook_key not in entity_penalties:
            entity_penalties[hook_key] = []
        entity_penalties[hook_key].append((blame.hook_penalty, blame.confidence))

        # Title
        title_key = f"{blame.category}:title:{blame.title_pattern}"
        if title_key not in entity_penalties:
            entity_penalties[title_key] = []
        entity_penalties[title_key].append((blame.title_penalty, blame.confidence))

    # Process each entity
    for full_key, penalties in entity_penalties.items():
        parts = full_key.split(":", 2)
        category, entity_type, entity_key = parts[0], parts[1], parts[2]

        # Get current state
        current = current_penalties.get(full_key, {})
        current_penalty = current.get("penalty_score", 0.0)
        current_ema = current.get("ema_penalty", 0.0)
        sample_count = current.get("sample_count", 0)

        # Aggregate new penalties (weighted by confidence)
        total_penalty = sum(p for p, _ in penalties)
        avg_confidence = sum(c for _, c in penalties) / len(penalties)

        # Update
        new_penalty, new_ema, was_capped, cap_reason = update_penalty_score(
            current_penalty,
            current_ema,
            total_penalty,
            sample_count + len(penalties),
            avg_confidence,
            config,
        )

        updates.append(PenaltyUpdate(
            entity_type=entity_type,
            entity_key=entity_key,
            category=category,
            old_penalty=current_penalty,
            new_penalty=new_penalty,
            delta=new_penalty - current_penalty,
            old_ema=current_ema,
            new_ema=new_ema,
            sample_count=sample_count + len(penalties),
            was_capped=was_capped,
            cap_reason=cap_reason,
        ))

    return updates


def get_penalty_interpretation(penalty: float) -> str:
    """
    Get human-readable interpretation of penalty score.

    Args:
        penalty: Penalty score 0-1

    Returns:
        Interpretation string
    """
    if penalty >= 0.8:
        return "Critical - entity consistently underperforms"
    elif penalty >= 0.5:
        return "High - multiple failure signals detected"
    elif penalty >= 0.3:
        return "Moderate - some failures attributed"
    elif penalty >= 0.1:
        return "Low - minor failures detected"
    else:
        return "Minimal - entity performing acceptably"


def should_flag_for_review(
    penalty: float,
    sample_count: int,
    threshold_penalty: float = 0.5,
    min_samples: int = 5,
) -> Tuple[bool, str]:
    """
    Determine if an entity should be flagged for human review.

    Args:
        penalty: Current penalty score
        sample_count: Number of failure samples
        threshold_penalty: Penalty threshold for flagging
        min_samples: Minimum samples before flagging

    Returns:
        Tuple of (should_flag, reason)
    """
    if sample_count < min_samples:
        return False, "Insufficient samples for reliable assessment"

    if penalty >= threshold_penalty:
        return True, f"Penalty ({penalty:.2f}) exceeds threshold ({threshold_penalty})"

    return False, "Penalty within acceptable range"


def calculate_recovery_time(
    current_penalty: float,
    config: Optional[PenaltyConfig] = None,
) -> int:
    """
    Estimate days until penalty decays to zero.

    Args:
        current_penalty: Current penalty score
        config: Penalty configuration

    Returns:
        Estimated days to full recovery
    """
    if config is None:
        config = PenaltyConfig()

    if current_penalty <= 0:
        return 0

    # Simple estimate: penalty / decay_rate_per_day + decay_start_days
    if config.decay_rate_per_day <= 0:
        return float("inf")

    decay_days = int(current_penalty / config.decay_rate_per_day)
    return config.decay_start_days + decay_days
