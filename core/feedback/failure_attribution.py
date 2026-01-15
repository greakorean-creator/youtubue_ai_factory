"""
Failure Attribution Module.

Phase 4.5: Maps detected failures to content entities (structure/hook/title).
Supports partial attribution where entities share blame proportionally
rather than assigning 100% blame to a single entity.

Attribution Strategy:
- Different failure types implicate different entities
- Early retention failures → Hook blame (primary)
- Watch ratio failures → Structure blame (primary)
- CTR failures → Title blame (primary)
- Pattern failures → Respective entity blame
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from youtube_ai_factory.core.feedback.failure_detection import (
    FailureType,
    DetectedFailure,
)


@dataclass
class BlameWeights:
    """Default blame distribution weights."""

    structure: float = 0.40
    hook: float = 0.40
    title: float = 0.20

    def validate(self) -> bool:
        """Validate weights sum to 1.0."""
        total = self.structure + self.hook + self.title
        return abs(total - 1.0) < 0.001

    def as_dict(self) -> Dict[str, float]:
        """Convert to dictionary."""
        return {
            "structure": self.structure,
            "hook": self.hook,
            "title": self.title,
        }


@dataclass
class FailureBlame:
    """Attribution result for a failure event."""

    failure_type: FailureType
    video_id: str
    category: str

    # Entity identifiers
    structure_template: str
    hook_type: str
    title_pattern: str

    # Blame proportions (sum to 1.0)
    structure_blame: float
    hook_blame: float
    title_blame: float

    # Computed penalties (severity * blame)
    structure_penalty: float
    hook_penalty: float
    title_penalty: float

    # Confidence in attribution
    confidence: float

    # Explanation
    attribution_reason: str

    # Source failure
    severity: float


# Failure type to blame mapping
# Each failure type has a primary entity and secondary implications
FAILURE_BLAME_MAPPING: Dict[FailureType, BlameWeights] = {
    # Performance failures
    FailureType.LOW_CTR: BlameWeights(
        structure=0.10, hook=0.20, title=0.70  # Title is primary for CTR
    ),
    FailureType.EARLY_RETENTION_DROP: BlameWeights(
        structure=0.10, hook=0.80, title=0.10  # Hook is primary for early retention
    ),
    FailureType.LOW_WATCH_RATIO: BlameWeights(
        structure=0.60, hook=0.25, title=0.15  # Structure is primary for retention
    ),
    FailureType.VELOCITY_STALL: BlameWeights(
        structure=0.35, hook=0.35, title=0.30  # Shared blame for velocity
    ),

    # Structural failures
    FailureType.HOOK_MISMATCH: BlameWeights(
        structure=0.10, hook=0.50, title=0.40  # Hook and title share blame
    ),
    FailureType.OVERLONG_HOOK: BlameWeights(
        structure=0.30, hook=0.60, title=0.10  # Hook is primary
    ),
    FailureType.MISSING_CTA: BlameWeights(
        structure=0.70, hook=0.15, title=0.15  # Structure is primary
    ),

    # Pattern failures
    FailureType.TITLE_PATTERN_FATIGUE: BlameWeights(
        structure=0.10, hook=0.10, title=0.80  # Title is primary
    ),
    FailureType.HOOK_OVERUSE: BlameWeights(
        structure=0.10, hook=0.80, title=0.10  # Hook is primary
    ),
    FailureType.STRUCTURE_OVER_REPRESENTATION: BlameWeights(
        structure=0.80, hook=0.10, title=0.10  # Structure is primary
    ),
}


def get_blame_weights_for_failure_type(
    failure_type: FailureType,
    custom_weights: Optional[Dict[str, float]] = None,
) -> BlameWeights:
    """
    Get blame weights for a specific failure type.

    Args:
        failure_type: The type of failure
        custom_weights: Optional custom override weights

    Returns:
        BlameWeights for the failure type
    """
    if custom_weights:
        return BlameWeights(
            structure=custom_weights.get("structure", 0.40),
            hook=custom_weights.get("hook", 0.40),
            title=custom_weights.get("title", 0.20),
        )

    return FAILURE_BLAME_MAPPING.get(
        failure_type,
        BlameWeights()  # Default even distribution
    )


def attribute_failure(
    failure: DetectedFailure,
    structure_template: str,
    hook_type: str,
    title_pattern: str,
    custom_weights: Optional[Dict[str, float]] = None,
) -> FailureBlame:
    """
    Attribute a failure to content entities.

    Args:
        failure: Detected failure event
        structure_template: Structure template used
        hook_type: Hook type used
        title_pattern: Title pattern used
        custom_weights: Optional custom blame weights

    Returns:
        FailureBlame with attribution breakdown
    """
    weights = get_blame_weights_for_failure_type(failure.failure_type, custom_weights)

    # Calculate penalties (severity * blame proportion)
    structure_penalty = failure.severity * weights.structure
    hook_penalty = failure.severity * weights.hook
    title_penalty = failure.severity * weights.title

    # Generate attribution reason
    reason = _generate_attribution_reason(failure, weights)

    return FailureBlame(
        failure_type=failure.failure_type,
        video_id=failure.video_id,
        category=failure.category,
        structure_template=structure_template,
        hook_type=hook_type,
        title_pattern=title_pattern,
        structure_blame=weights.structure,
        hook_blame=weights.hook,
        title_blame=weights.title,
        structure_penalty=round(structure_penalty, 4),
        hook_penalty=round(hook_penalty, 4),
        title_penalty=round(title_penalty, 4),
        confidence=failure.confidence * _calculate_attribution_confidence(failure, weights),
        attribution_reason=reason,
        severity=failure.severity,
    )


def batch_attribute_failures(
    failures: List[DetectedFailure],
    content_metadata: Dict[str, Any],
    custom_weights: Optional[Dict[FailureType, Dict[str, float]]] = None,
) -> List[FailureBlame]:
    """
    Attribute multiple failures to content entities.

    Args:
        failures: List of detected failures
        content_metadata: Dict with structure_template, hook_type, title_pattern
        custom_weights: Optional per-failure-type custom weights

    Returns:
        List of FailureBlame objects
    """
    structure_template = content_metadata.get("structure_template", "unknown")
    hook_type = content_metadata.get("hook_type", "unknown")
    title_pattern = content_metadata.get("title_pattern", "unknown")

    results = []

    for failure in failures:
        weights = None
        if custom_weights and failure.failure_type in custom_weights:
            weights = custom_weights[failure.failure_type]

        blame = attribute_failure(
            failure,
            structure_template,
            hook_type,
            title_pattern,
            weights,
        )
        results.append(blame)

    return results


def aggregate_blame_by_entity(
    blame_results: List[FailureBlame],
) -> Dict[str, Dict[str, float]]:
    """
    Aggregate blame across multiple failures by entity.

    Args:
        blame_results: List of FailureBlame objects

    Returns:
        Dict with aggregated penalties by entity type and key
    """
    aggregated = {
        "structure": {},
        "hook": {},
        "title": {},
    }

    for blame in blame_results:
        # Aggregate structure penalties
        key = f"{blame.category}:{blame.structure_template}"
        if key not in aggregated["structure"]:
            aggregated["structure"][key] = {
                "total_penalty": 0.0,
                "total_blame": 0.0,
                "failure_count": 0,
            }
        aggregated["structure"][key]["total_penalty"] += blame.structure_penalty
        aggregated["structure"][key]["total_blame"] += blame.structure_blame * blame.severity
        aggregated["structure"][key]["failure_count"] += 1

        # Aggregate hook penalties
        key = f"{blame.category}:{blame.hook_type}"
        if key not in aggregated["hook"]:
            aggregated["hook"][key] = {
                "total_penalty": 0.0,
                "total_blame": 0.0,
                "failure_count": 0,
            }
        aggregated["hook"][key]["total_penalty"] += blame.hook_penalty
        aggregated["hook"][key]["total_blame"] += blame.hook_blame * blame.severity
        aggregated["hook"][key]["failure_count"] += 1

        # Aggregate title penalties
        key = f"{blame.category}:{blame.title_pattern}"
        if key not in aggregated["title"]:
            aggregated["title"][key] = {
                "total_penalty": 0.0,
                "total_blame": 0.0,
                "failure_count": 0,
            }
        aggregated["title"][key]["total_penalty"] += blame.title_penalty
        aggregated["title"][key]["total_blame"] += blame.title_blame * blame.severity
        aggregated["title"][key]["failure_count"] += 1

    return aggregated


def _generate_attribution_reason(
    failure: DetectedFailure,
    weights: BlameWeights,
) -> str:
    """
    Generate human-readable attribution reason.

    Args:
        failure: The failure being attributed
        weights: Blame weights used

    Returns:
        Explanation string
    """
    primary_entity = _get_primary_blamed_entity(weights)
    primary_pct = int(getattr(weights, primary_entity) * 100)

    reasons = {
        FailureType.LOW_CTR: f"Low CTR primarily attributed to title ({primary_pct}% blame) - title may not attract clicks",
        FailureType.EARLY_RETENTION_DROP: f"Early retention drop primarily attributed to hook ({primary_pct}% blame) - hook may not engage viewers",
        FailureType.LOW_WATCH_RATIO: f"Low watch ratio primarily attributed to structure ({primary_pct}% blame) - content structure may not retain attention",
        FailureType.VELOCITY_STALL: "Velocity stall shared across all entities - content may not be compelling enough for sustained sharing",
        FailureType.HOOK_MISMATCH: "Hook mismatch - title promise doesn't align with hook delivery",
        FailureType.OVERLONG_HOOK: f"Overlong hook primarily attributed to hook ({primary_pct}% blame) - hook exceeds optimal duration",
        FailureType.MISSING_CTA: f"Missing CTA primarily attributed to structure ({primary_pct}% blame) - expected CTA not present",
        FailureType.TITLE_PATTERN_FATIGUE: f"Title pattern fatigue primarily attributed to title ({primary_pct}% blame) - pattern overused",
        FailureType.HOOK_OVERUSE: f"Hook overuse primarily attributed to hook ({primary_pct}% blame) - hook type saturated",
        FailureType.STRUCTURE_OVER_REPRESENTATION: f"Structure over-representation primarily attributed to structure ({primary_pct}% blame) - structure overused",
    }

    return reasons.get(
        failure.failure_type,
        f"Failure attributed: structure={weights.structure:.0%}, hook={weights.hook:.0%}, title={weights.title:.0%}"
    )


def _get_primary_blamed_entity(weights: BlameWeights) -> str:
    """Get the entity with highest blame weight."""
    if weights.structure >= weights.hook and weights.structure >= weights.title:
        return "structure"
    elif weights.hook >= weights.title:
        return "hook"
    else:
        return "title"


def _calculate_attribution_confidence(
    failure: DetectedFailure,
    weights: BlameWeights,
) -> float:
    """
    Calculate confidence in the attribution.

    Higher confidence when:
    - One entity clearly responsible (high weight)
    - Failure type is well-defined

    Args:
        failure: The failure being attributed
        weights: Blame weights

    Returns:
        Confidence multiplier 0-1
    """
    # Higher confidence when blame is concentrated
    max_weight = max(weights.structure, weights.hook, weights.title)

    # If one entity has >60% blame, high confidence
    if max_weight >= 0.6:
        return 0.9
    # If fairly distributed (each around 33%), lower confidence
    elif max_weight <= 0.4:
        return 0.6
    else:
        return 0.75


def get_attribution_summary(blame: FailureBlame) -> str:
    """
    Get human-readable summary of attribution.

    Args:
        blame: FailureBlame to summarize

    Returns:
        Summary string
    """
    lines = [
        f"Failure: {blame.failure_type.value}",
        f"Video: {blame.video_id}",
        f"Severity: {blame.severity:.2f}",
        f"",
        "Attribution Breakdown:",
        f"  Structure ({blame.structure_template}): {blame.structure_blame:.0%} blame, {blame.structure_penalty:.4f} penalty",
        f"  Hook ({blame.hook_type}): {blame.hook_blame:.0%} blame, {blame.hook_penalty:.4f} penalty",
        f"  Title ({blame.title_pattern}): {blame.title_blame:.0%} blame, {blame.title_penalty:.4f} penalty",
        f"",
        f"Confidence: {blame.confidence:.2f}",
        f"Reason: {blame.attribution_reason}",
    ]

    return "\n".join(lines)
