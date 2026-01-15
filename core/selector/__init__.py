"""
Phase 7: Fully Autonomous Selector (Penalty-Aware Selection Engine)

This module enables automatic selection of Structure / Hook / Title patterns
by balancing positive performance signals (Phase 6) with negative failure
signals (Phase 4.5).

IMPORTANT: This system is DISABLED BY DEFAULT.
Enable via config: ENABLE_AUTONOMOUS_SELECTOR = True

Key Principles:
1. Penalty-aware, not penalty-driven - penalties reduce probability, never hard-ban
2. Stability over short-term gains - prevent oscillation and collapse
3. Explainability-first - every selection is decomposable and auditable
4. Gradual autonomy - supports partial rollout and safe rollback
"""

from youtube_ai_factory.core.selector.autonomous_selector import (
    AutonomousSelector,
    SelectionCandidate,
    compute_blended_weight,
    select_with_penalties,
)
from youtube_ai_factory.core.selector.guardrails import (
    GuardrailConfig,
    apply_guardrails,
    check_diversity_constraint,
    check_exposure_guarantee,
    apply_penalty_cap,
)
from youtube_ai_factory.core.selector.explainability import (
    SelectionExplanation,
    generate_selection_explanation,
    format_decision_report,
)

__all__ = [
    # Core selector
    "AutonomousSelector",
    "SelectionCandidate",
    "compute_blended_weight",
    "select_with_penalties",
    # Guardrails
    "GuardrailConfig",
    "apply_guardrails",
    "check_diversity_constraint",
    "check_exposure_guarantee",
    "apply_penalty_cap",
    # Explainability
    "SelectionExplanation",
    "generate_selection_explanation",
    "format_decision_report",
]
