"""
Diagnostics Module.

Phase 4.5: Generates human-readable explanations for failures
and entity performance diagnostics.

Key Features:
- Explainable failure reports
- Entity-level diagnostics
- Trend analysis
- Actionable recommendations (observation only)
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from youtube_ai_factory.core.feedback.failure_detection import (
    FailureType,
    DetectedFailure,
)
from youtube_ai_factory.core.feedback.failure_attribution import FailureBlame
from youtube_ai_factory.core.feedback.penalty_update import (
    get_penalty_interpretation,
    calculate_recovery_time,
)


@dataclass
class FailureExplanation:
    """Human-readable explanation of a failure."""

    video_id: str
    failure_type: str
    severity_level: str  # "critical", "high", "moderate", "low"

    # What happened
    what_failed: str

    # Why it's a problem
    why_matters: str

    # What to observe (not action - read-only)
    observation_notes: str

    # Supporting data
    metrics_summary: str


@dataclass
class EntityDiagnostic:
    """Diagnostic report for a content entity."""

    entity_type: str  # "structure", "hook", "title"
    entity_key: str
    category: str

    # Status
    health_status: str  # "healthy", "warning", "critical"
    penalty_score: float
    sample_count: int

    # Failure breakdown
    failure_types: Dict[str, int]  # {failure_type: count}
    most_common_failure: Optional[str]

    # Trend
    trend_direction: str  # "improving", "stable", "declining"

    # Human-readable summary
    summary: str
    observations: List[str]


def generate_failure_explanation(failure: DetectedFailure) -> FailureExplanation:
    """
    Generate human-readable explanation for a failure.

    Args:
        failure: Detected failure event

    Returns:
        FailureExplanation with what/why/observe breakdown
    """
    severity_level = _get_severity_level(failure.severity)

    what_failed = _explain_what_failed(failure)
    why_matters = _explain_why_matters(failure)
    observation_notes = _generate_observation_notes(failure)
    metrics_summary = _format_metrics_summary(failure.metrics_snapshot)

    return FailureExplanation(
        video_id=failure.video_id,
        failure_type=failure.failure_type.value,
        severity_level=severity_level,
        what_failed=what_failed,
        why_matters=why_matters,
        observation_notes=observation_notes,
        metrics_summary=metrics_summary,
    )


def generate_entity_diagnostic(
    entity_type: str,
    entity_key: str,
    category: str,
    penalty_data: Dict[str, Any],
    failure_history: List[DetectedFailure],
) -> EntityDiagnostic:
    """
    Generate diagnostic report for a content entity.

    Args:
        entity_type: "structure", "hook", or "title"
        entity_key: Entity identifier
        category: Content category
        penalty_data: Penalty score data
        failure_history: Recent failures involving this entity

    Returns:
        EntityDiagnostic with health assessment
    """
    penalty_score = penalty_data.get("penalty_score", 0.0)
    sample_count = penalty_data.get("sample_count", 0)

    # Determine health status
    health_status = _determine_health_status(penalty_score, sample_count)

    # Count failure types
    failure_types = {}
    for failure in failure_history:
        ft = failure.failure_type.value
        failure_types[ft] = failure_types.get(ft, 0) + 1

    most_common = max(failure_types.keys(), key=lambda k: failure_types[k]) if failure_types else None

    # Determine trend
    trend = _analyze_trend(failure_history)

    # Generate summary and observations
    summary = _generate_entity_summary(
        entity_type, entity_key, health_status, penalty_score, sample_count
    )
    observations = _generate_entity_observations(
        entity_type, failure_types, most_common, trend
    )

    return EntityDiagnostic(
        entity_type=entity_type,
        entity_key=entity_key,
        category=category,
        health_status=health_status,
        penalty_score=penalty_score,
        sample_count=sample_count,
        failure_types=failure_types,
        most_common_failure=most_common,
        trend_direction=trend,
        summary=summary,
        observations=observations,
    )


def format_failure_report(
    failures: List[DetectedFailure],
    attributions: List[FailureBlame],
    category: str,
) -> str:
    """
    Format a complete failure report for human review.

    Args:
        failures: List of detected failures
        attributions: List of failure attributions
        category: Content category

    Returns:
        Formatted report string
    """
    lines = [
        "=" * 60,
        f"FAILURE FEEDBACK REPORT - {category.upper()}",
        f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}",
        "=" * 60,
        "",
        f"Total Failures Detected: {len(failures)}",
        "",
    ]

    # Group by failure type
    by_type = {}
    for f in failures:
        ft = f.failure_type.value
        if ft not in by_type:
            by_type[ft] = []
        by_type[ft].append(f)

    lines.append("FAILURE BREAKDOWN BY TYPE:")
    lines.append("-" * 40)
    for ft, flist in sorted(by_type.items(), key=lambda x: -len(x[1])):
        avg_severity = sum(f.severity for f in flist) / len(flist)
        lines.append(f"  {ft}: {len(flist)} occurrences (avg severity: {avg_severity:.2f})")
    lines.append("")

    # Top failures by severity
    lines.append("TOP 5 FAILURES BY SEVERITY:")
    lines.append("-" * 40)
    sorted_failures = sorted(failures, key=lambda f: -f.severity)[:5]
    for i, f in enumerate(sorted_failures, 1):
        lines.append(f"  {i}. {f.failure_type.value} - Video {f.video_id}")
        lines.append(f"     Severity: {f.severity:.2f} | {f.explanation}")
    lines.append("")

    # Attribution summary
    lines.append("ATTRIBUTION SUMMARY:")
    lines.append("-" * 40)

    struct_blame = sum(a.structure_penalty for a in attributions)
    hook_blame = sum(a.hook_penalty for a in attributions)
    title_blame = sum(a.title_penalty for a in attributions)
    total_blame = struct_blame + hook_blame + title_blame

    if total_blame > 0:
        lines.append(f"  Structure: {struct_blame:.3f} ({struct_blame/total_blame:.0%} of blame)")
        lines.append(f"  Hook: {hook_blame:.3f} ({hook_blame/total_blame:.0%} of blame)")
        lines.append(f"  Title: {title_blame:.3f} ({title_blame/total_blame:.0%} of blame)")
    else:
        lines.append("  No attributions recorded")
    lines.append("")

    # Footer
    lines.append("=" * 60)
    lines.append("NOTE: This report is OBSERVATIONAL ONLY.")
    lines.append("No generation changes are made based on these findings.")
    lines.append("=" * 60)

    return "\n".join(lines)


def format_entity_report(diagnostics: List[EntityDiagnostic]) -> str:
    """
    Format a report of entity diagnostics.

    Args:
        diagnostics: List of entity diagnostics

    Returns:
        Formatted report string
    """
    lines = [
        "=" * 60,
        "ENTITY HEALTH REPORT",
        f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}",
        "=" * 60,
        "",
    ]

    # Group by health status
    critical = [d for d in diagnostics if d.health_status == "critical"]
    warning = [d for d in diagnostics if d.health_status == "warning"]
    healthy = [d for d in diagnostics if d.health_status == "healthy"]

    lines.append(f"Summary: {len(critical)} critical, {len(warning)} warning, {len(healthy)} healthy")
    lines.append("")

    if critical:
        lines.append("CRITICAL ENTITIES:")
        lines.append("-" * 40)
        for d in critical:
            lines.append(f"  [{d.entity_type.upper()}] {d.entity_key}")
            lines.append(f"    Category: {d.category}")
            lines.append(f"    Penalty: {d.penalty_score:.3f} | Samples: {d.sample_count}")
            lines.append(f"    Most common failure: {d.most_common_failure or 'N/A'}")
            lines.append(f"    Trend: {d.trend_direction}")
            lines.append("")

    if warning:
        lines.append("WARNING ENTITIES:")
        lines.append("-" * 40)
        for d in warning:
            lines.append(f"  [{d.entity_type.upper()}] {d.entity_key}")
            lines.append(f"    Penalty: {d.penalty_score:.3f} | Trend: {d.trend_direction}")
        lines.append("")

    lines.append("=" * 60)
    lines.append("NOTE: This report is OBSERVATIONAL ONLY.")
    lines.append("=" * 60)

    return "\n".join(lines)


# --- Helper Functions ---


def _get_severity_level(severity: float) -> str:
    """Convert severity float to level string."""
    if severity >= 0.8:
        return "critical"
    elif severity >= 0.5:
        return "high"
    elif severity >= 0.3:
        return "moderate"
    else:
        return "low"


def _explain_what_failed(failure: DetectedFailure) -> str:
    """Generate what-failed explanation."""
    explanations = {
        FailureType.LOW_CTR: "Click-through rate fell significantly below category average",
        FailureType.EARLY_RETENTION_DROP: "Viewers dropped off within the first 3 seconds",
        FailureType.LOW_WATCH_RATIO: "Viewers watched only a small portion of the video",
        FailureType.VELOCITY_STALL: "Initial view momentum did not sustain",
        FailureType.HOOK_MISMATCH: "The hook did not deliver on the title's promise",
        FailureType.OVERLONG_HOOK: "The hook exceeded optimal duration for engagement",
        FailureType.MISSING_CTA: "Expected call-to-action was not present",
        FailureType.TITLE_PATTERN_FATIGUE: "This title pattern has been used too frequently",
        FailureType.HOOK_OVERUSE: "This hook type has been used too frequently",
        FailureType.STRUCTURE_OVER_REPRESENTATION: "This structure has been over-used",
    }
    return explanations.get(failure.failure_type, failure.explanation or "Unknown failure")


def _explain_why_matters(failure: DetectedFailure) -> str:
    """Generate why-matters explanation."""
    explanations = {
        FailureType.LOW_CTR: "Low CTR means the thumbnail/title combination isn't compelling enough to drive clicks, reducing reach",
        FailureType.EARLY_RETENTION_DROP: "Early drops signal hook failure - if viewers leave in first 3 seconds, the algorithm won't promote the video",
        FailureType.LOW_WATCH_RATIO: "Low watch time signals content quality issues - the algorithm deprioritizes videos that don't hold attention",
        FailureType.VELOCITY_STALL: "Velocity stalls indicate the content isn't shareable - organic growth potential is limited",
        FailureType.HOOK_MISMATCH: "Mismatch between promise and delivery leads to viewer disappointment and negative signals",
        FailureType.OVERLONG_HOOK: "Extended hooks lose impatient viewers - Shorts viewers expect immediate value",
        FailureType.MISSING_CTA: "Without CTA, engagement opportunities are lost and viewer action is not captured",
        FailureType.TITLE_PATTERN_FATIGUE: "Audience becomes blind to repetitive patterns, reducing effectiveness over time",
        FailureType.HOOK_OVERUSE: "Hook saturation reduces impact - viewers recognize and tune out familiar openings",
        FailureType.STRUCTURE_OVER_REPRESENTATION: "Predictable structures fail to surprise - variety maintains audience interest",
    }
    return explanations.get(failure.failure_type, "This failure type impacts content performance")


def _generate_observation_notes(failure: DetectedFailure) -> str:
    """Generate observation notes (not actionable - read-only)."""
    notes = {
        FailureType.LOW_CTR: "Observe if title patterns with higher CTR share common characteristics",
        FailureType.EARLY_RETENTION_DROP: "Note which hook types maintain attention past 3 seconds",
        FailureType.LOW_WATCH_RATIO: "Track if certain structures correlate with better retention",
        FailureType.VELOCITY_STALL: "Monitor if specific content types sustain momentum better",
        FailureType.HOOK_MISMATCH: "Compare title-hook alignment in successful videos",
        FailureType.OVERLONG_HOOK: "Note optimal hook duration in high-performing content",
        FailureType.MISSING_CTA: "Observe CTA presence in videos with high engagement",
        FailureType.TITLE_PATTERN_FATIGUE: "Track pattern usage frequency vs performance decay",
        FailureType.HOOK_OVERUSE: "Monitor hook variety in consistently performing channels",
        FailureType.STRUCTURE_OVER_REPRESENTATION: "Observe structure diversity in top performers",
    }
    return notes.get(failure.failure_type, "Continue monitoring this failure type")


def _format_metrics_summary(metrics: Dict[str, Any]) -> str:
    """Format metrics snapshot as summary string."""
    if not metrics:
        return "No metrics available"

    parts = []
    for key, value in metrics.items():
        if isinstance(value, float):
            if "ratio" in key or "rate" in key or key.startswith("retention"):
                parts.append(f"{key}: {value:.1%}")
            else:
                parts.append(f"{key}: {value:.2f}")
        else:
            parts.append(f"{key}: {value}")

    return " | ".join(parts)


def _determine_health_status(penalty: float, sample_count: int) -> str:
    """Determine entity health status."""
    if sample_count < 3:
        return "healthy"  # Not enough data

    if penalty >= 0.5:
        return "critical"
    elif penalty >= 0.25:
        return "warning"
    else:
        return "healthy"


def _analyze_trend(failures: List[DetectedFailure]) -> str:
    """Analyze failure trend over time."""
    if len(failures) < 3:
        return "stable"

    # Sort by detection time
    sorted_failures = sorted(failures, key=lambda f: f.detected_at)

    # Compare first half vs second half severity
    mid = len(sorted_failures) // 2
    first_half_avg = sum(f.severity for f in sorted_failures[:mid]) / mid
    second_half_avg = sum(f.severity for f in sorted_failures[mid:]) / (len(sorted_failures) - mid)

    if second_half_avg > first_half_avg * 1.2:
        return "declining"
    elif second_half_avg < first_half_avg * 0.8:
        return "improving"
    else:
        return "stable"


def _generate_entity_summary(
    entity_type: str,
    entity_key: str,
    health_status: str,
    penalty: float,
    sample_count: int,
) -> str:
    """Generate entity summary string."""
    interpretation = get_penalty_interpretation(penalty)

    return (
        f"{entity_type.title()} '{entity_key}' is {health_status}. "
        f"Penalty: {penalty:.3f} ({interpretation}). "
        f"Based on {sample_count} failure samples."
    )


def _generate_entity_observations(
    entity_type: str,
    failure_types: Dict[str, int],
    most_common: Optional[str],
    trend: str,
) -> List[str]:
    """Generate observation notes for entity."""
    observations = []

    if most_common:
        observations.append(
            f"Most common failure: {most_common} ({failure_types[most_common]} occurrences)"
        )

    if trend == "declining":
        observations.append("Performance has been declining - more failures recently")
    elif trend == "improving":
        observations.append("Performance appears to be improving")

    if entity_type == "hook" and "early_retention_drop" in failure_types:
        observations.append("Hook may not be engaging viewers effectively")

    if entity_type == "structure" and "low_watch_ratio" in failure_types:
        observations.append("Structure may not be retaining viewer attention")

    if entity_type == "title" and "low_ctr" in failure_types:
        observations.append("Title pattern may not be compelling enough for clicks")

    return observations
