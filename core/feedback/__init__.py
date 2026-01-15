"""
Phase 4.5: Quality & Learning Loop (Failure-Aware Feedback Engine)

This module provides failure detection and attribution without
affecting generation. All outputs are stored, logged, and observed only.

IMPORTANT: This system is DORMANT BY DEFAULT.
Enable via config: ENABLE_FAILURE_FEEDBACK = True
"""

from youtube_ai_factory.core.feedback.failure_detection import (
    FailureType,
    DetectedFailure,
    detect_failures,
    detect_performance_failures,
    detect_structural_failures,
    detect_pattern_failures,
)
from youtube_ai_factory.core.feedback.failure_attribution import (
    FailureBlame,
    attribute_failure,
    get_blame_weights_for_failure_type,
)
from youtube_ai_factory.core.feedback.penalty_update import (
    update_penalty_score,
    apply_penalty_ema,
    get_penalty_for_entity,
)
from youtube_ai_factory.core.feedback.diagnostics import (
    generate_failure_explanation,
    generate_entity_diagnostic,
    format_failure_report,
)

__all__ = [
    # Detection
    "FailureType",
    "DetectedFailure",
    "detect_failures",
    "detect_performance_failures",
    "detect_structural_failures",
    "detect_pattern_failures",
    # Attribution
    "FailureBlame",
    "attribute_failure",
    "get_blame_weights_for_failure_type",
    # Penalty
    "update_penalty_score",
    "apply_penalty_ema",
    "get_penalty_for_entity",
    # Diagnostics
    "generate_failure_explanation",
    "generate_entity_diagnostic",
    "format_failure_report",
]
