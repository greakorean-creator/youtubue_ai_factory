"""GPT-based analysis modules."""

from core.analysis.client import (
    GPTClient,
    SYSTEM_ROLE,
    get_client,
)
from core.analysis.hook import (
    HookClassification,
    analyze_hook,
)
from core.analysis.structure import (
    ScriptStructure,
    analyze_structure,
)
from core.analysis.pattern import (
    PatternAggregation,
    DailyReportContent,
    aggregate_patterns,
    generate_report_content,
)

__all__ = [
    # client
    "GPTClient",
    "SYSTEM_ROLE",
    "get_client",
    # hook
    "HookClassification",
    "analyze_hook",
    # structure
    "ScriptStructure",
    "analyze_structure",
    # pattern
    "PatternAggregation",
    "DailyReportContent",
    "aggregate_patterns",
    "generate_report_content",
]
