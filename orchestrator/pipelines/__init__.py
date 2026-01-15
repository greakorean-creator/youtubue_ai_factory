"""Pipeline orchestration modules."""

from youtube_ai_factory.orchestrator.pipelines.scoring import run_scoring_pipeline
from youtube_ai_factory.orchestrator.pipelines.analysis import run_analysis_pipeline
from youtube_ai_factory.orchestrator.pipelines.reporting import run_reporting_pipeline
from youtube_ai_factory.orchestrator.pipelines.feedback import (
    run_feedback_pipeline,
    get_score_summary,
)
from youtube_ai_factory.orchestrator.pipelines.failure_feedback import (
    run_failure_feedback_pipeline,
    get_penalty_report,
    is_failure_feedback_enabled,
)

__all__ = [
    "run_scoring_pipeline",
    "run_analysis_pipeline",
    "run_reporting_pipeline",
    # Phase 6: Feedback & Attribution
    "run_feedback_pipeline",
    "get_score_summary",
    # Phase 4.5: Failure Feedback (DISABLED BY DEFAULT)
    "run_failure_feedback_pipeline",
    "get_penalty_report",
    "is_failure_feedback_enabled",
]
