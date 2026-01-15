"""
Guardrails Module - Safety Limits for Autonomous Selection.

Phase 7: Mandatory guardrails to ensure stable, fair selection:

1. Maximum Penalty Impact - Penalties can't reduce weight by more than X%
2. Minimum Exposure Guarantee - Every entity gets minimum selection probability
3. Diversity Protection - Prevent single entity dominance
4. Temporal Smoothing - EMA on weights, cooldown for large shifts

These guardrails are NON-NEGOTIABLE and cannot be disabled.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from youtube_ai_factory.core.selector.autonomous_selector import SelectionCandidate


@dataclass
class GuardrailConfig:
    """Configuration for selection guardrails."""

    # Penalty impact limits
    max_penalty_impact_pct: float = 0.15  # Max 15% weight reduction from penalty

    # Exposure guarantees
    min_entity_exposure_pct: float = 0.05  # Min 5% selection probability

    # Diversity protection
    max_entity_dominance_pct: float = 0.40  # Max 40% for any single entity

    # Temporal smoothing
    weight_ema_alpha: float = 0.2  # EMA smoothing factor
    cooldown_threshold: float = 0.20  # Weight shift requiring cooldown
    cooldown_periods: int = 3  # Periods to spread large shifts

    # Minimum samples
    min_samples_for_penalty: int = 5  # Min samples before penalty applies

    @classmethod
    def from_db_config(cls, config) -> "GuardrailConfig":
        """Create from database config object."""
        if config is None:
            return cls()
        return cls(
            max_penalty_impact_pct=config.max_penalty_impact_pct,
            min_entity_exposure_pct=config.min_entity_exposure_pct,
            max_entity_dominance_pct=config.max_entity_dominance_pct,
            weight_ema_alpha=config.weight_ema_alpha,
            cooldown_threshold=config.cooldown_threshold,
            cooldown_periods=config.cooldown_periods,
        )


@dataclass
class GuardrailResult:
    """Result of applying guardrails to a candidate."""

    original_weight: float
    adjusted_weight: float
    guardrails_triggered: List[str] = field(default_factory=list)
    adjustments: Dict[str, float] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)


def apply_guardrails(
    candidate: "SelectionCandidate",
    all_candidates: List["SelectionCandidate"],
    config: Optional[GuardrailConfig] = None,
) -> GuardrailResult:
    """
    Apply all guardrails to a selection candidate.

    Args:
        candidate: The candidate being evaluated
        all_candidates: All candidates in the selection pool
        config: Guardrail configuration

    Returns:
        GuardrailResult with adjusted weight and triggered guardrails
    """
    if config is None:
        config = GuardrailConfig()

    result = GuardrailResult(
        original_weight=candidate.raw_weight,
        adjusted_weight=candidate.raw_weight,
    )

    # Guardrail 1: Cap penalty impact
    result = _apply_penalty_cap(candidate, result, config)

    # Guardrail 2: Ensure minimum exposure
    result = _apply_exposure_guarantee(candidate, all_candidates, result, config)

    # Guardrail 3: Limit dominance
    result = _apply_diversity_constraint(candidate, all_candidates, result, config)

    # Guardrail 4: Temporal smoothing (if history available)
    if candidate.previous_weight is not None:
        result = _apply_temporal_smoothing(candidate, result, config)

    return result


def _apply_penalty_cap(
    candidate: "SelectionCandidate",
    result: GuardrailResult,
    config: GuardrailConfig,
) -> GuardrailResult:
    """
    Cap the impact of penalties on weight.

    Ensures penalties can never reduce weight by more than max_penalty_impact_pct.
    This prevents single failures from completely suppressing entities.
    """
    if candidate.penalty_score <= 0:
        return result

    # Calculate weight without penalty
    base_weight = (
        candidate.viral_score * 0.3 +
        candidate.performance_score * candidate.performance_confidence * 0.5
    )

    # Calculate maximum allowed penalty reduction
    max_reduction = base_weight * config.max_penalty_impact_pct

    # Calculate actual penalty impact
    actual_penalty_impact = base_weight - candidate.raw_weight

    if actual_penalty_impact > max_reduction:
        # Cap the penalty impact
        capped_weight = base_weight - max_reduction
        adjustment = capped_weight - result.adjusted_weight

        result.adjusted_weight = capped_weight
        result.guardrails_triggered.append("penalty_cap")
        result.adjustments["penalty_cap"] = adjustment
        result.notes.append(
            f"Penalty impact capped at {config.max_penalty_impact_pct:.0%} "
            f"(would have been {actual_penalty_impact/base_weight:.0%})"
        )

    return result


def _apply_exposure_guarantee(
    candidate: "SelectionCandidate",
    all_candidates: List["SelectionCandidate"],
    result: GuardrailResult,
    config: GuardrailConfig,
) -> GuardrailResult:
    """
    Ensure minimum exposure probability for all entities.

    No entity may be completely excluded from selection.
    This enables exploration and recovery from temporary failures.
    """
    # Calculate what the current probability would be
    total_weight = sum(c.raw_weight for c in all_candidates)
    if total_weight <= 0:
        return result

    current_prob = result.adjusted_weight / total_weight
    min_prob = config.min_entity_exposure_pct

    if current_prob < min_prob:
        # Calculate weight needed for minimum exposure
        needed_weight = min_prob * total_weight
        adjustment = needed_weight - result.adjusted_weight

        result.adjusted_weight = needed_weight
        result.guardrails_triggered.append("exposure_guarantee")
        result.adjustments["exposure_guarantee"] = adjustment
        result.notes.append(
            f"Weight boosted to guarantee {min_prob:.0%} minimum exposure "
            f"(was {current_prob:.1%})"
        )

    return result


def _apply_diversity_constraint(
    candidate: "SelectionCandidate",
    all_candidates: List["SelectionCandidate"],
    result: GuardrailResult,
    config: GuardrailConfig,
) -> GuardrailResult:
    """
    Prevent single entity dominance.

    Caps any entity's selection probability to prevent
    the system from collapsing to a single pattern.
    """
    total_weight = sum(c.raw_weight for c in all_candidates)
    if total_weight <= 0:
        return result

    current_prob = result.adjusted_weight / total_weight
    max_prob = config.max_entity_dominance_pct

    if current_prob > max_prob:
        # Cap weight to enforce maximum probability
        capped_weight = max_prob * total_weight
        adjustment = capped_weight - result.adjusted_weight

        result.adjusted_weight = capped_weight
        result.guardrails_triggered.append("diversity_cap")
        result.adjustments["diversity_cap"] = adjustment
        result.notes.append(
            f"Weight capped to prevent dominance (was {current_prob:.0%}, "
            f"max {max_prob:.0%})"
        )

    return result


def _apply_temporal_smoothing(
    candidate: "SelectionCandidate",
    result: GuardrailResult,
    config: GuardrailConfig,
) -> GuardrailResult:
    """
    Apply EMA smoothing to prevent rapid weight oscillation.

    Large weight changes are spread over multiple periods
    using exponential moving average.
    """
    if candidate.previous_weight is None:
        return result

    previous = candidate.previous_weight
    current = result.adjusted_weight

    # Calculate weight change
    delta = abs(current - previous)
    delta_pct = delta / max(0.01, previous)

    # Check if cooldown needed
    if delta_pct > config.cooldown_threshold:
        # Apply EMA smoothing
        smoothed = previous + config.weight_ema_alpha * (current - previous)
        adjustment = smoothed - result.adjusted_weight

        result.adjusted_weight = smoothed
        result.guardrails_triggered.append("temporal_smoothing")
        result.adjustments["temporal_smoothing"] = adjustment
        result.notes.append(
            f"Weight change smoothed (delta {delta_pct:.0%} > threshold "
            f"{config.cooldown_threshold:.0%})"
        )

    return result


def check_diversity_constraint(
    weights: Dict[str, float],
    max_dominance: float = 0.40,
) -> Dict[str, Any]:
    """
    Check if weights satisfy diversity constraints.

    Args:
        weights: Dict of entity_key -> weight
        max_dominance: Maximum allowed weight proportion

    Returns:
        Dict with check results and any violations
    """
    total = sum(weights.values())
    if total <= 0:
        return {"passed": True, "violations": []}

    violations = []
    for key, weight in weights.items():
        proportion = weight / total
        if proportion > max_dominance:
            violations.append({
                "entity_key": key,
                "proportion": proportion,
                "max_allowed": max_dominance,
            })

    return {
        "passed": len(violations) == 0,
        "violations": violations,
        "max_proportion": max(weights.values()) / total if weights else 0,
    }


def check_exposure_guarantee(
    weights: Dict[str, float],
    min_exposure: float = 0.05,
) -> Dict[str, Any]:
    """
    Check if all entities meet minimum exposure requirement.

    Args:
        weights: Dict of entity_key -> weight
        min_exposure: Minimum required weight proportion

    Returns:
        Dict with check results and any violations
    """
    total = sum(weights.values())
    if total <= 0:
        return {"passed": True, "violations": []}

    violations = []
    for key, weight in weights.items():
        proportion = weight / total
        if proportion < min_exposure:
            violations.append({
                "entity_key": key,
                "proportion": proportion,
                "min_required": min_exposure,
            })

    return {
        "passed": len(violations) == 0,
        "violations": violations,
        "min_proportion": min(weights.values()) / total if weights else 0,
    }


def apply_penalty_cap(
    penalty_impact: float,
    max_impact_pct: float = 0.15,
) -> Tuple[float, bool]:
    """
    Cap penalty impact to maximum allowed percentage.

    Args:
        penalty_impact: Calculated penalty impact (weight reduction)
        max_impact_pct: Maximum allowed impact as proportion

    Returns:
        Tuple of (capped_impact, was_capped)
    """
    if penalty_impact <= max_impact_pct:
        return penalty_impact, False

    return max_impact_pct, True


def calculate_weight_stability(
    weight_history: List[float],
    window: int = 5,
) -> Dict[str, float]:
    """
    Calculate weight stability metrics from history.

    Args:
        weight_history: List of historical weights
        window: Number of periods to analyze

    Returns:
        Dict with stability metrics
    """
    if len(weight_history) < 2:
        return {
            "variance": 0.0,
            "max_delta": 0.0,
            "trend": 0.0,
            "is_stable": True,
        }

    recent = weight_history[-window:] if len(weight_history) >= window else weight_history

    # Calculate variance
    mean = sum(recent) / len(recent)
    variance = sum((w - mean) ** 2 for w in recent) / len(recent)

    # Calculate max delta
    deltas = [abs(recent[i] - recent[i-1]) for i in range(1, len(recent))]
    max_delta = max(deltas) if deltas else 0.0

    # Calculate trend (positive = increasing, negative = decreasing)
    if len(recent) >= 2:
        trend = (recent[-1] - recent[0]) / len(recent)
    else:
        trend = 0.0

    # Determine stability
    is_stable = variance < 0.01 and max_delta < 0.1

    return {
        "variance": variance,
        "max_delta": max_delta,
        "trend": trend,
        "is_stable": is_stable,
    }


# Import Tuple for type hint
from typing import Tuple
