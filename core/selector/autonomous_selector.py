"""
Autonomous Selector - Core Weight Computation.

Phase 7: Computes blended selection weights by combining:
- Viral scores (base signal)
- Performance scores from Phase 6 (positive signal)
- Penalty scores from Phase 4.5 (negative signal)

Key Formula:
    final_weight = viral_score
                 + performance_score × performance_confidence
                 - penalty_score × penalty_confidence × penalty_factor

All selections are logged with full explainability.
"""

import math
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from youtube_ai_factory.core.selector.guardrails import (
    GuardrailConfig,
    apply_guardrails,
    GuardrailResult,
)
from youtube_ai_factory.core.selector.explainability import (
    SelectionExplanation,
    generate_selection_explanation,
)


@dataclass
class SelectorConfig:
    """Configuration for autonomous selection."""

    # Enable flags
    enabled: bool = False
    shadow_mode: bool = True  # Compute but don't apply

    # Weight blending ratios
    penalty_blend_ratio: float = 0.5
    performance_blend_ratio: float = 0.5
    viral_score_base_weight: float = 0.3

    # Confidence handling
    min_confidence_for_penalty: float = 0.3
    max_confidence_cap: float = 0.9

    # Stability
    weight_ema_alpha: float = 0.2
    cooldown_threshold: float = 0.20
    cooldown_periods: int = 3

    # Exploration
    exploration_rate: float = 0.10
    exploration_mode: str = "softmax_floor"

    # Requirements
    min_samples_for_autonomous: int = 10

    @classmethod
    def from_db_config(cls, config) -> "SelectorConfig":
        """Create from database config object."""
        if config is None:
            return cls()
        return cls(
            enabled=config.enable_autonomous_selector,
            shadow_mode=config.shadow_mode,
            penalty_blend_ratio=config.penalty_blend_ratio,
            performance_blend_ratio=config.performance_blend_ratio,
            viral_score_base_weight=config.viral_score_base_weight,
            min_confidence_for_penalty=config.min_confidence_for_penalty,
            max_confidence_cap=config.max_confidence_cap,
            weight_ema_alpha=config.weight_ema_alpha,
            cooldown_threshold=config.cooldown_threshold,
            cooldown_periods=config.cooldown_periods,
            exploration_rate=config.exploration_rate,
            exploration_mode=config.exploration_mode,
            min_samples_for_autonomous=config.min_samples_for_autonomous,
        )


@dataclass
class SelectionCandidate:
    """A candidate entity for selection with all score components."""

    entity_type: str  # "structure", "hook", or "title"
    entity_key: str
    category: str

    # Score components (0-1 normalized)
    viral_score: float = 0.5
    performance_score: float = 0.5
    performance_confidence: float = 0.0
    penalty_score: float = 0.0
    penalty_confidence: float = 0.0

    # Sample counts
    performance_samples: int = 0
    penalty_samples: int = 0

    # Computed values (filled by selector)
    raw_weight: float = 0.0
    adjusted_weight: float = 0.0
    final_weight: float = 0.0

    # Metadata
    previous_weight: Optional[float] = None
    weight_history: List[float] = field(default_factory=list)


@dataclass
class SelectionResult:
    """Result of autonomous selection."""

    selected: SelectionCandidate
    all_candidates: List[SelectionCandidate]
    explanations: List[SelectionExplanation]

    # Execution metadata
    session_id: str
    execution_mode: str  # "autonomous", "shadow", "manual"
    category: str
    entity_type: str

    # Guardrail info
    guardrails_applied: List[str]

    # Timestamps
    computed_at: datetime = field(default_factory=datetime.utcnow)


class AutonomousSelector:
    """
    Phase 7 Autonomous Selector Engine.

    Computes penalty-aware selection weights and returns ranked
    candidates with full explainability.
    """

    def __init__(
        self,
        config: Optional[SelectorConfig] = None,
        guardrail_config: Optional[GuardrailConfig] = None,
    ):
        """
        Initialize the autonomous selector.

        Args:
            config: Selector configuration
            guardrail_config: Guardrail configuration
        """
        self.config = config or SelectorConfig()
        self.guardrail_config = guardrail_config or GuardrailConfig()
        self.session_id = str(uuid.uuid4())[:8]

    def is_enabled(self) -> bool:
        """Check if autonomous selection is enabled."""
        return self.config.enabled

    def is_shadow_mode(self) -> bool:
        """Check if running in shadow mode."""
        return self.config.shadow_mode

    def select(
        self,
        candidates: List[SelectionCandidate],
        category: str,
        entity_type: str,
    ) -> SelectionResult:
        """
        Select the best candidate using penalty-aware weighting.

        Args:
            candidates: List of selection candidates
            category: Content category
            entity_type: Type of entity being selected

        Returns:
            SelectionResult with selected candidate and explanations
        """
        if not candidates:
            raise ValueError("No candidates provided for selection")

        # Step 1: Compute raw weights for all candidates
        for candidate in candidates:
            candidate.raw_weight = self._compute_raw_weight(candidate)

        # Step 2: Apply guardrails
        guardrail_results = []
        for candidate in candidates:
            result = apply_guardrails(
                candidate,
                candidates,
                self.guardrail_config,
            )
            candidate.adjusted_weight = result.adjusted_weight
            guardrail_results.append(result)

        # Step 3: Normalize weights
        total_weight = sum(c.adjusted_weight for c in candidates)
        if total_weight > 0:
            for candidate in candidates:
                candidate.final_weight = candidate.adjusted_weight / total_weight
        else:
            # Fallback to uniform distribution
            uniform = 1.0 / len(candidates)
            for candidate in candidates:
                candidate.final_weight = uniform

        # Step 4: Apply exploration if configured
        if self.config.exploration_rate > 0:
            self._apply_exploration(candidates)

        # Step 5: Select candidate
        selected = self._select_candidate(candidates)

        # Step 6: Generate explanations
        explanations = []
        for candidate, guardrail_result in zip(candidates, guardrail_results):
            explanation = generate_selection_explanation(
                candidate,
                guardrail_result,
                was_selected=(candidate == selected),
            )
            explanations.append(explanation)

        # Step 7: Sort by final weight
        candidates_sorted = sorted(candidates, key=lambda c: -c.final_weight)

        # Collect applied guardrails
        guardrails_applied = []
        for result in guardrail_results:
            guardrails_applied.extend(result.guardrails_triggered)
        guardrails_applied = list(set(guardrails_applied))

        execution_mode = "shadow" if self.config.shadow_mode else "autonomous"

        return SelectionResult(
            selected=selected,
            all_candidates=candidates_sorted,
            explanations=explanations,
            session_id=self.session_id,
            execution_mode=execution_mode,
            category=category,
            entity_type=entity_type,
            guardrails_applied=guardrails_applied,
        )

    def _compute_raw_weight(self, candidate: SelectionCandidate) -> float:
        """
        Compute raw selection weight using the blending formula.

        Formula:
            weight = viral_score × base_weight
                   + performance_score × perf_confidence × perf_blend
                   - penalty_score × penalty_confidence × penalty_blend
        """
        config = self.config

        # Viral score component
        viral_component = candidate.viral_score * config.viral_score_base_weight

        # Performance component (positive signal)
        perf_confidence = min(
            candidate.performance_confidence,
            config.max_confidence_cap,
        )
        perf_component = (
            candidate.performance_score *
            perf_confidence *
            config.performance_blend_ratio
        )

        # Penalty component (negative signal)
        # Only apply if confidence meets minimum threshold
        if candidate.penalty_confidence >= config.min_confidence_for_penalty:
            penalty_confidence = min(
                candidate.penalty_confidence,
                config.max_confidence_cap,
            )
            penalty_component = (
                candidate.penalty_score *
                penalty_confidence *
                config.penalty_blend_ratio
            )
        else:
            penalty_component = 0.0

        # Combine components
        raw_weight = viral_component + perf_component - penalty_component

        # Ensure non-negative
        return max(0.01, raw_weight)

    def _apply_exploration(self, candidates: List[SelectionCandidate]) -> None:
        """Apply exploration to prevent local optima."""
        if self.config.exploration_mode == "softmax_floor":
            # Ensure minimum probability for all candidates
            floor = self.config.exploration_rate / len(candidates)
            for candidate in candidates:
                if candidate.final_weight < floor:
                    candidate.final_weight = floor

            # Renormalize
            total = sum(c.final_weight for c in candidates)
            for candidate in candidates:
                candidate.final_weight /= total

        elif self.config.exploration_mode == "epsilon_greedy":
            # With probability epsilon, assign uniform weights
            import random
            if random.random() < self.config.exploration_rate:
                uniform = 1.0 / len(candidates)
                for candidate in candidates:
                    candidate.final_weight = uniform

    def _select_candidate(
        self,
        candidates: List[SelectionCandidate],
    ) -> SelectionCandidate:
        """Select a candidate based on final weights."""
        import random

        weights = [c.final_weight for c in candidates]
        selected_idx = random.choices(range(len(candidates)), weights=weights)[0]

        return candidates[selected_idx]


def compute_blended_weight(
    viral_score: float,
    performance_score: float,
    performance_confidence: float,
    penalty_score: float,
    penalty_confidence: float,
    config: Optional[SelectorConfig] = None,
) -> Tuple[float, Dict[str, float]]:
    """
    Compute blended selection weight with component breakdown.

    Args:
        viral_score: Base viral score (0-1)
        performance_score: Phase 6 performance score (0-1)
        performance_confidence: Confidence in performance score
        penalty_score: Phase 4.5 penalty score (0-1)
        penalty_confidence: Confidence in penalty score
        config: Optional selector config

    Returns:
        Tuple of (final_weight, components_dict)
    """
    if config is None:
        config = SelectorConfig()

    # Compute components
    viral_component = viral_score * config.viral_score_base_weight

    perf_confidence = min(performance_confidence, config.max_confidence_cap)
    perf_component = performance_score * perf_confidence * config.performance_blend_ratio

    if penalty_confidence >= config.min_confidence_for_penalty:
        pen_confidence = min(penalty_confidence, config.max_confidence_cap)
        penalty_component = penalty_score * pen_confidence * config.penalty_blend_ratio
    else:
        penalty_component = 0.0

    final_weight = max(0.01, viral_component + perf_component - penalty_component)

    components = {
        "viral_component": viral_component,
        "performance_component": perf_component,
        "penalty_component": penalty_component,
        "final_weight": final_weight,
    }

    return final_weight, components


def select_with_penalties(
    candidates: List[Dict[str, Any]],
    category: str,
    entity_type: str,
    config: Optional[SelectorConfig] = None,
    guardrail_config: Optional[GuardrailConfig] = None,
) -> SelectionResult:
    """
    Convenience function to perform penalty-aware selection.

    Args:
        candidates: List of candidate dicts with score components
        category: Content category
        entity_type: Type of entity being selected
        config: Optional selector config
        guardrail_config: Optional guardrail config

    Returns:
        SelectionResult
    """
    # Convert dicts to SelectionCandidate objects
    selection_candidates = []
    for c in candidates:
        candidate = SelectionCandidate(
            entity_type=entity_type,
            entity_key=c["entity_key"],
            category=category,
            viral_score=c.get("viral_score", 0.5),
            performance_score=c.get("performance_score", 0.5),
            performance_confidence=c.get("performance_confidence", 0.0),
            penalty_score=c.get("penalty_score", 0.0),
            penalty_confidence=c.get("penalty_confidence", 0.0),
            performance_samples=c.get("performance_samples", 0),
            penalty_samples=c.get("penalty_samples", 0),
        )
        selection_candidates.append(candidate)

    # Create selector and run
    selector = AutonomousSelector(config, guardrail_config)
    return selector.select(selection_candidates, category, entity_type)
