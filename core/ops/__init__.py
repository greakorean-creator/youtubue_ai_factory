"""
Phase 8: Human Ops & Governance Layer

This module provides:
- 8.1: System Operations Dashboard (monitoring)
- 8.2: Content Review & Approval Console (human-in-the-loop)
- 8.3: Governance & Policy Control Panel (controls)

Key Principles:
1. Visibility - See how the system is performing
2. Control - Override AI decisions when necessary
3. Safety - Enforce guardrails outside AI logic
4. Trust - All decisions are explainable and traceable
"""

from core.ops.dashboard import (
    DashboardService,
    get_kpi_overview,
    get_health_metrics,
    get_diversity_metrics,
    get_failure_monitoring,
    get_selector_diagnostics,
)
from core.ops.review import (
    ReviewService,
    get_content_queue,
    approve_content,
    reject_content,
    edit_content,
)
from core.ops.governance import (
    GovernanceService,
    get_governance_config,
    update_governance_config,
    freeze_pattern,
    unfreeze_pattern,
    check_safety_rules,
)

__all__ = [
    # Dashboard (8.1)
    "DashboardService",
    "get_kpi_overview",
    "get_health_metrics",
    "get_diversity_metrics",
    "get_failure_monitoring",
    "get_selector_diagnostics",
    # Review (8.2)
    "ReviewService",
    "get_content_queue",
    "approve_content",
    "reject_content",
    "edit_content",
    # Governance (8.3)
    "GovernanceService",
    "get_governance_config",
    "update_governance_config",
    "freeze_pattern",
    "unfreeze_pattern",
    "check_safety_rules",
]
