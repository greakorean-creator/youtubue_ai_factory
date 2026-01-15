"""
Failure Detection Module.

Phase 4.5: Detects failure signals from performance snapshots.
Outputs normalized failure events that are typed and attributable.

Failure Types:
1. Performance-Based Failures
   - Low CTR (below category baseline)
   - Early retention drop (first 3-5 seconds)
   - Low watch ratio
   - Velocity stall after initial spike

2. Structural Failures
   - Hook mismatch (title vs hook inconsistency)
   - Overlong hook duration
   - Missing CTA where expected

3. Pattern-Level Failures
   - Title pattern fatigue
   - Hook overuse saturation
   - Structure over-representation
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class FailureType(Enum):
    """Enumeration of failure types."""

    # Performance-based failures
    LOW_CTR = "low_ctr"
    EARLY_RETENTION_DROP = "early_retention_drop"
    LOW_WATCH_RATIO = "low_watch_ratio"
    VELOCITY_STALL = "velocity_stall"

    # Structural failures
    HOOK_MISMATCH = "hook_mismatch"
    OVERLONG_HOOK = "overlong_hook"
    MISSING_CTA = "missing_cta"

    # Pattern-level failures
    TITLE_PATTERN_FATIGUE = "title_pattern_fatigue"
    HOOK_OVERUSE = "hook_overuse"
    STRUCTURE_OVER_REPRESENTATION = "structure_over_representation"


@dataclass
class FailureThresholds:
    """Configurable thresholds for failure detection."""

    # Performance thresholds
    ctr_failure_threshold: float = 0.02  # Below 2% CTR
    retention_3s_failure_threshold: float = 0.30  # Below 30% at 3s
    watch_ratio_failure_threshold: float = 0.20  # Below 20% watch ratio
    velocity_stall_threshold: float = 0.5  # 50% velocity drop

    # Structural thresholds
    max_hook_duration_seconds: float = 5.0  # Hook over 5s is too long

    # Pattern fatigue thresholds
    hook_overuse_threshold: int = 10  # Same hook used 10+ times in 7 days
    title_pattern_fatigue_threshold: int = 5  # Same pattern 5+ times
    structure_over_representation_threshold: int = 15  # Same structure 15+ times

    @classmethod
    def from_config(cls, config: Optional[Dict[str, Any]] = None) -> "FailureThresholds":
        """Create thresholds from config dict."""
        if config is None:
            return cls()
        return cls(
            ctr_failure_threshold=config.get("ctr_failure_threshold", 0.02),
            retention_3s_failure_threshold=config.get("retention_3s_failure_threshold", 0.30),
            watch_ratio_failure_threshold=config.get("watch_ratio_failure_threshold", 0.20),
            velocity_stall_threshold=config.get("velocity_stall_threshold", 0.5),
            max_hook_duration_seconds=config.get("max_hook_duration_seconds", 5.0),
            hook_overuse_threshold=config.get("hook_overuse_threshold", 10),
            title_pattern_fatigue_threshold=config.get("title_pattern_fatigue_threshold", 5),
            structure_over_representation_threshold=config.get(
                "structure_over_representation_threshold", 15
            ),
        )


@dataclass
class DetectedFailure:
    """A detected failure event."""

    failure_type: FailureType
    severity: float  # 0-1 scale (1 = most severe)
    confidence: float  # 0-1 confidence in detection

    # Context
    video_id: str
    category: str
    detected_at: datetime = field(default_factory=datetime.utcnow)
    hours_since_upload: Optional[int] = None

    # Metrics that triggered detection
    metrics_snapshot: Dict[str, Any] = field(default_factory=dict)

    # Human-readable explanation
    explanation: str = ""

    # Additional context
    subtype: Optional[str] = None  # More specific classification


def detect_failures(
    video_id: str,
    category: str,
    performance_snapshot: Dict[str, Any],
    content_metadata: Dict[str, Any],
    usage_stats: Optional[Dict[str, Any]] = None,
    thresholds: Optional[FailureThresholds] = None,
) -> List[DetectedFailure]:
    """
    Detect all failure signals for a video.

    Args:
        video_id: Video identifier
        category: Content category
        performance_snapshot: Performance metrics dict
        content_metadata: Structure, hook, title info
        usage_stats: Optional pattern usage statistics
        thresholds: Optional custom thresholds

    Returns:
        List of detected failures
    """
    if thresholds is None:
        thresholds = FailureThresholds()

    failures = []

    # Detect performance-based failures
    perf_failures = detect_performance_failures(
        video_id, category, performance_snapshot, thresholds
    )
    failures.extend(perf_failures)

    # Detect structural failures
    struct_failures = detect_structural_failures(
        video_id, category, content_metadata, performance_snapshot, thresholds
    )
    failures.extend(struct_failures)

    # Detect pattern-level failures
    if usage_stats:
        pattern_failures = detect_pattern_failures(
            video_id, category, content_metadata, usage_stats, thresholds
        )
        failures.extend(pattern_failures)

    return failures


def detect_performance_failures(
    video_id: str,
    category: str,
    snapshot: Dict[str, Any],
    thresholds: FailureThresholds,
) -> List[DetectedFailure]:
    """
    Detect performance-based failures from metrics snapshot.

    Args:
        video_id: Video identifier
        category: Content category
        snapshot: Performance metrics
        thresholds: Detection thresholds

    Returns:
        List of detected performance failures
    """
    failures = []
    hours = snapshot.get("hours_since_upload", 0)

    # Low CTR detection
    ctr = snapshot.get("ctr")
    if ctr is not None and ctr < thresholds.ctr_failure_threshold:
        severity = _calculate_severity(
            ctr, thresholds.ctr_failure_threshold, lower_is_worse=True
        )
        failures.append(DetectedFailure(
            failure_type=FailureType.LOW_CTR,
            severity=severity,
            confidence=0.9 if hours >= 24 else 0.6,
            video_id=video_id,
            category=category,
            hours_since_upload=hours,
            metrics_snapshot={"ctr": ctr, "threshold": thresholds.ctr_failure_threshold},
            explanation=f"CTR ({ctr:.2%}) is below baseline ({thresholds.ctr_failure_threshold:.2%})",
        ))

    # Early retention drop (3s mark)
    retention_3s = snapshot.get("retention_3s")
    if retention_3s is not None and retention_3s < thresholds.retention_3s_failure_threshold:
        severity = _calculate_severity(
            retention_3s, thresholds.retention_3s_failure_threshold, lower_is_worse=True
        )
        failures.append(DetectedFailure(
            failure_type=FailureType.EARLY_RETENTION_DROP,
            severity=severity,
            confidence=0.95,  # Retention is reliable signal
            video_id=video_id,
            category=category,
            hours_since_upload=hours,
            metrics_snapshot={
                "retention_3s": retention_3s,
                "threshold": thresholds.retention_3s_failure_threshold,
            },
            explanation=f"3-second retention ({retention_3s:.1%}) indicates hook failure",
        ))

    # Low watch ratio
    watch_ratio = snapshot.get("avg_watch_ratio")
    if watch_ratio is not None and watch_ratio < thresholds.watch_ratio_failure_threshold:
        severity = _calculate_severity(
            watch_ratio, thresholds.watch_ratio_failure_threshold, lower_is_worse=True
        )
        failures.append(DetectedFailure(
            failure_type=FailureType.LOW_WATCH_RATIO,
            severity=severity,
            confidence=0.85,
            video_id=video_id,
            category=category,
            hours_since_upload=hours,
            metrics_snapshot={
                "watch_ratio": watch_ratio,
                "threshold": thresholds.watch_ratio_failure_threshold,
            },
            explanation=f"Watch ratio ({watch_ratio:.1%}) suggests content doesn't retain viewers",
        ))

    # Velocity stall detection
    early_velocity = snapshot.get("early_velocity")
    late_velocity = snapshot.get("late_velocity") or snapshot.get("view_velocity")
    if early_velocity and late_velocity and early_velocity > 0:
        velocity_ratio = late_velocity / early_velocity
        if velocity_ratio < thresholds.velocity_stall_threshold:
            severity = _calculate_severity(
                velocity_ratio, thresholds.velocity_stall_threshold, lower_is_worse=True
            )
            failures.append(DetectedFailure(
                failure_type=FailureType.VELOCITY_STALL,
                severity=severity,
                confidence=0.7,  # Velocity can be noisy
                video_id=video_id,
                category=category,
                hours_since_upload=hours,
                metrics_snapshot={
                    "early_velocity": early_velocity,
                    "late_velocity": late_velocity,
                    "velocity_ratio": velocity_ratio,
                },
                explanation=f"View velocity dropped {(1-velocity_ratio):.0%} after initial spike",
            ))

    return failures


def detect_structural_failures(
    video_id: str,
    category: str,
    content_metadata: Dict[str, Any],
    performance_snapshot: Dict[str, Any],
    thresholds: FailureThresholds,
) -> List[DetectedFailure]:
    """
    Detect structural failures from content analysis.

    Args:
        video_id: Video identifier
        category: Content category
        content_metadata: Structure, hook, title info
        performance_snapshot: Performance metrics
        thresholds: Detection thresholds

    Returns:
        List of detected structural failures
    """
    failures = []
    hours = performance_snapshot.get("hours_since_upload", 0)

    # Hook mismatch detection (title vs hook inconsistency)
    title = content_metadata.get("title", "")
    hook_type = content_metadata.get("hook_type", "")
    hook_text = content_metadata.get("hook_text", "")

    if title and hook_type and hook_text:
        mismatch_score = _detect_hook_mismatch(title, hook_type, hook_text)
        if mismatch_score > 0.5:  # Significant mismatch
            failures.append(DetectedFailure(
                failure_type=FailureType.HOOK_MISMATCH,
                severity=mismatch_score,
                confidence=0.7,
                video_id=video_id,
                category=category,
                hours_since_upload=hours,
                metrics_snapshot={
                    "title": title,
                    "hook_type": hook_type,
                    "mismatch_score": mismatch_score,
                },
                explanation=f"Title and hook type '{hook_type}' appear inconsistent",
                subtype="title_hook_inconsistency",
            ))

    # Overlong hook detection
    hook_duration = content_metadata.get("hook_duration_seconds")
    if hook_duration and hook_duration > thresholds.max_hook_duration_seconds:
        severity = min(1.0, (hook_duration - thresholds.max_hook_duration_seconds) / 5.0)
        failures.append(DetectedFailure(
            failure_type=FailureType.OVERLONG_HOOK,
            severity=severity,
            confidence=0.9,
            video_id=video_id,
            category=category,
            hours_since_upload=hours,
            metrics_snapshot={
                "hook_duration": hook_duration,
                "max_duration": thresholds.max_hook_duration_seconds,
            },
            explanation=f"Hook duration ({hook_duration:.1f}s) exceeds optimal length",
        ))

    # Missing CTA detection
    has_cta = content_metadata.get("has_cta", True)
    structure = content_metadata.get("structure_template", "")
    cta_expected = "cta" in structure.lower() or "call" in structure.lower()

    if cta_expected and not has_cta:
        failures.append(DetectedFailure(
            failure_type=FailureType.MISSING_CTA,
            severity=0.5,  # Moderate severity
            confidence=0.8,
            video_id=video_id,
            category=category,
            hours_since_upload=hours,
            metrics_snapshot={
                "has_cta": has_cta,
                "structure": structure,
            },
            explanation="Structure expects CTA but none was detected",
        ))

    return failures


def detect_pattern_failures(
    video_id: str,
    category: str,
    content_metadata: Dict[str, Any],
    usage_stats: Dict[str, Any],
    thresholds: FailureThresholds,
) -> List[DetectedFailure]:
    """
    Detect pattern-level failures (fatigue, overuse).

    Args:
        video_id: Video identifier
        category: Content category
        content_metadata: Structure, hook, title info
        usage_stats: Pattern usage statistics
        thresholds: Detection thresholds

    Returns:
        List of detected pattern failures
    """
    failures = []

    # Hook overuse detection
    hook_type = content_metadata.get("hook_type", "")
    hook_usage = usage_stats.get("hook_usage", {}).get(hook_type, 0)

    if hook_usage >= thresholds.hook_overuse_threshold:
        severity = min(1.0, (hook_usage - thresholds.hook_overuse_threshold) / 10)
        failures.append(DetectedFailure(
            failure_type=FailureType.HOOK_OVERUSE,
            severity=severity,
            confidence=0.85,
            video_id=video_id,
            category=category,
            metrics_snapshot={
                "hook_type": hook_type,
                "usage_count": hook_usage,
                "threshold": thresholds.hook_overuse_threshold,
            },
            explanation=f"Hook type '{hook_type}' used {hook_usage} times recently (saturation risk)",
        ))

    # Title pattern fatigue
    title_pattern = content_metadata.get("title_pattern", "")
    pattern_usage = usage_stats.get("title_pattern_usage", {}).get(title_pattern, 0)

    if pattern_usage >= thresholds.title_pattern_fatigue_threshold:
        severity = min(1.0, (pattern_usage - thresholds.title_pattern_fatigue_threshold) / 5)
        failures.append(DetectedFailure(
            failure_type=FailureType.TITLE_PATTERN_FATIGUE,
            severity=severity,
            confidence=0.75,
            video_id=video_id,
            category=category,
            metrics_snapshot={
                "title_pattern": title_pattern,
                "usage_count": pattern_usage,
                "threshold": thresholds.title_pattern_fatigue_threshold,
            },
            explanation=f"Title pattern '{title_pattern}' showing fatigue ({pattern_usage} uses)",
        ))

    # Structure over-representation
    structure = content_metadata.get("structure_template", "")
    structure_usage = usage_stats.get("structure_usage", {}).get(structure, 0)

    if structure_usage >= thresholds.structure_over_representation_threshold:
        severity = min(
            1.0,
            (structure_usage - thresholds.structure_over_representation_threshold) / 15
        )
        failures.append(DetectedFailure(
            failure_type=FailureType.STRUCTURE_OVER_REPRESENTATION,
            severity=severity,
            confidence=0.7,
            video_id=video_id,
            category=category,
            metrics_snapshot={
                "structure": structure,
                "usage_count": structure_usage,
                "threshold": thresholds.structure_over_representation_threshold,
            },
            explanation=f"Structure '{structure}' is over-represented ({structure_usage} uses)",
        ))

    return failures


def _calculate_severity(
    value: float,
    threshold: float,
    lower_is_worse: bool = True,
) -> float:
    """
    Calculate severity based on how far value deviates from threshold.

    Args:
        value: Actual value
        threshold: Threshold value
        lower_is_worse: If True, values below threshold are failures

    Returns:
        Severity score 0-1
    """
    if lower_is_worse:
        if value >= threshold:
            return 0.0
        # How much below threshold as ratio
        deviation = (threshold - value) / threshold
    else:
        if value <= threshold:
            return 0.0
        deviation = (value - threshold) / threshold

    # Cap at 1.0 and apply sigmoid-like smoothing
    return min(1.0, deviation * 1.5)


def _detect_hook_mismatch(title: str, hook_type: str, hook_text: str) -> float:
    """
    Detect mismatch between title promise and hook delivery.

    Args:
        title: Video title
        hook_type: Classified hook type
        hook_text: Actual hook text

    Returns:
        Mismatch score 0-1 (higher = more mismatched)
    """
    title_lower = title.lower()
    hook_lower = hook_text.lower()

    # Define expected patterns for each hook type
    hook_patterns = {
        "prohibition": ["don't", "stop", "never", "avoid", "quit"],
        "promise": ["i'll", "here's", "how to", "let me", "watch"],
        "curiosity": ["secret", "believe", "surprising", "hidden", "discover"],
        "shock": ["wrong", "actually", "change", "truth", "realize"],
        "question": ["?", "ever", "wonder", "what if", "why"],
        "authority": ["expert", "years", "professional", "experience"],
        "contrast": ["but", "however", "instead", "unlike", "versus"],
    }

    expected_patterns = hook_patterns.get(hook_type, [])
    if not expected_patterns:
        return 0.0

    # Check if title suggests the hook type
    title_matches = sum(1 for p in expected_patterns if p in title_lower)

    # Check if hook text delivers on that type
    hook_matches = sum(1 for p in expected_patterns if p in hook_lower)

    # Mismatch if title suggests type but hook doesn't deliver
    if title_matches > 0 and hook_matches == 0:
        return 0.7
    elif title_matches > 0 and hook_matches < title_matches / 2:
        return 0.4

    return 0.0


def get_category_baseline(
    category: str,
    metric: str,
) -> Optional[float]:
    """
    Get baseline value for a metric in a category.

    Args:
        category: Content category
        metric: Metric name (ctr, retention_3s, etc.)

    Returns:
        Baseline value or None
    """
    # Default baselines by category
    # These should be computed from actual data in production
    defaults = {
        "ctr": 0.03,
        "retention_3s": 0.45,
        "watch_ratio": 0.35,
    }

    return defaults.get(metric)
