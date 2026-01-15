"""Score engine modules."""

from youtube_ai_factory.core.score_engine.base_metrics import (
    GrowthMetrics,
    calculate_acceleration,
    compute_metrics,
    get_views_at_hour,
)
from youtube_ai_factory.core.score_engine.viral_score import (
    WEIGHT_ACCELERATION,
    WEIGHT_ENGAGEMENT,
    WEIGHT_GROWTH_SPEED,
    WEIGHT_RETENTION,
    ViralScore,
    compute_score,
    get_score_interpretation,
    normalize,
)
from youtube_ai_factory.core.score_engine.nps import (
    NPSWeights,
    NPSResult,
    PerformanceMetrics,
    compute_nps,
    compute_nps_from_snapshot,
    get_nps_interpretation,
)
from youtube_ai_factory.core.score_engine.attribution import (
    AttributionSplit,
    AttributionResult,
    calculate_attribution,
    extract_title_pattern,
    update_score_ema,
    apply_staleness_decay,
    detect_outlier,
    batch_attribute,
    aggregate_credits,
)
from youtube_ai_factory.core.score_engine.reliability import (
    ConfidenceFactors,
    ReliabilityConfig,
    calculate_sample_confidence,
    calculate_recency_confidence,
    calculate_consistency_confidence,
    calculate_combined_confidence,
    calculate_selection_weight,
    should_allow_autonomous_update,
    get_confidence_level,
)

__all__ = [
    # base_metrics
    "GrowthMetrics",
    "compute_metrics",
    "get_views_at_hour",
    "calculate_acceleration",
    # viral_score
    "ViralScore",
    "compute_score",
    "normalize",
    "get_score_interpretation",
    "WEIGHT_GROWTH_SPEED",
    "WEIGHT_ACCELERATION",
    "WEIGHT_ENGAGEMENT",
    "WEIGHT_RETENTION",
    # nps (Phase 6)
    "NPSWeights",
    "NPSResult",
    "PerformanceMetrics",
    "compute_nps",
    "compute_nps_from_snapshot",
    "get_nps_interpretation",
    # attribution (Phase 6)
    "AttributionSplit",
    "AttributionResult",
    "calculate_attribution",
    "extract_title_pattern",
    "update_score_ema",
    "apply_staleness_decay",
    "detect_outlier",
    "batch_attribute",
    "aggregate_credits",
    # reliability (Phase 6)
    "ConfidenceFactors",
    "ReliabilityConfig",
    "calculate_sample_confidence",
    "calculate_recency_confidence",
    "calculate_consistency_confidence",
    "calculate_combined_confidence",
    "calculate_selection_weight",
    "should_allow_autonomous_update",
    "get_confidence_level",
]
