"""
Database package.
"""

from src.database.connection import get_db_session, get_engine, Base
from src.database.models import (
    Video,
    TrendingCandidate,
    ScriptAnalysis,
    AnalysisStatus,
    Transcript,
    PatternResult,
    CandidateContent,
    StructureScore,
    HookScore,
    TitlePatternScore,
    VideoPerformanceSnapshot,
    UploadedVideo,
    # Phase 4.5 models
    FailureEvent,
    FailureAttribution,
    PenaltyScore,
    FailureFeedbackConfig,
    # Phase 7 models
    SelectionDecision,
    AutonomousSelectorConfig,
    SelectorWeightHistory,
    # Phase 8 models
    ReviewLog,
    GovernanceConfig,
    FrozenPattern,
    DecisionAuditTrail,
    UploadQueue,
    DailyMetrics,
)

__all__ = [
    "get_db_session",
    "get_engine",
    "Base",
    "Video",
    "TrendingCandidate",
    "ScriptAnalysis",
    "AnalysisStatus",
    "Transcript",
    "PatternResult",
    "CandidateContent",
    "StructureScore",
    "HookScore",
    "TitlePatternScore",
    "VideoPerformanceSnapshot",
    "UploadedVideo",
    # Phase 4.5
    "FailureEvent",
    "FailureAttribution",
    "PenaltyScore",
    "FailureFeedbackConfig",
    # Phase 7
    "SelectionDecision",
    "AutonomousSelectorConfig",
    "SelectorWeightHistory",
    # Phase 8
    "ReviewLog",
    "GovernanceConfig",
    "FrozenPattern",
    "DecisionAuditTrail",
    "UploadQueue",
    "DailyMetrics",
]
