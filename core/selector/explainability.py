"""
Explainability Module - Structured Decision Explanations.

Phase 7: Every selection decision must be decomposable and auditable.
This module generates structured explanations for each decision.

Output Format:
{
  "entity_type": "structure",
  "entity_key": "A1_FAST_REVEAL",
  "viral_score": 0.42,
  "performance_score": 0.31,
  "penalty_score": -0.12,
  "confidence": 0.76,
  "final_weight": 0.29,
  "decision_notes": [
    "Penalty reduced weight by 9%",
    "High confidence based on 42 samples"
  ]
}
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from youtube_ai_factory.core.selector.autonomous_selector import SelectionCandidate
    from youtube_ai_factory.core.selector.guardrails import GuardrailResult


@dataclass
class SelectionExplanation:
    """Structured explanation for a selection decision."""

    entity_type: str
    entity_key: str
    category: str

    # Score components
    viral_score: float
    performance_score: float
    penalty_score: float
    confidence: float  # Combined confidence
    final_weight: float

    # Decision context
    decision_notes: List[str] = field(default_factory=list)
    guardrails_applied: List[str] = field(default_factory=list)
    penalty_impact_pct: Optional[float] = None

    # Selection outcome
    was_selected: bool = False
    selection_rank: int = 0

    # Metadata
    performance_samples: int = 0
    penalty_samples: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary format."""
        return {
            "entity_type": self.entity_type,
            "entity_key": self.entity_key,
            "category": self.category,
            "viral_score": round(self.viral_score, 4),
            "performance_score": round(self.performance_score, 4),
            "penalty_score": round(-self.penalty_score, 4),  # Negative for display
            "confidence": round(self.confidence, 4),
            "final_weight": round(self.final_weight, 4),
            "decision_notes": self.decision_notes,
            "guardrails_applied": self.guardrails_applied,
            "penalty_impact_pct": self.penalty_impact_pct,
            "was_selected": self.was_selected,
            "selection_rank": self.selection_rank,
            "performance_samples": self.performance_samples,
            "penalty_samples": self.penalty_samples,
        }

    def to_json_str(self) -> str:
        """Convert to JSON string."""
        import json
        return json.dumps(self.to_dict(), indent=2)


def generate_selection_explanation(
    candidate: "SelectionCandidate",
    guardrail_result: "GuardrailResult",
    was_selected: bool = False,
) -> SelectionExplanation:
    """
    Generate explanation for a selection candidate.

    Args:
        candidate: The selection candidate
        guardrail_result: Result of guardrail application
        was_selected: Whether this candidate was selected

    Returns:
        SelectionExplanation with full decision breakdown
    """
    notes = []

    # Calculate combined confidence
    combined_confidence = _calculate_combined_confidence(
        candidate.performance_confidence,
        candidate.penalty_confidence,
        candidate.performance_samples,
        candidate.penalty_samples,
    )

    # Add confidence notes
    if candidate.performance_samples > 0:
        notes.append(
            f"Performance confidence: {candidate.performance_confidence:.0%} "
            f"({candidate.performance_samples} samples)"
        )

    if candidate.penalty_samples > 0:
        notes.append(
            f"Penalty confidence: {candidate.penalty_confidence:.0%} "
            f"({candidate.penalty_samples} samples)"
        )

    # Calculate penalty impact
    penalty_impact_pct = None
    if candidate.penalty_score > 0 and guardrail_result.original_weight > 0:
        base_without_penalty = (
            candidate.viral_score * 0.3 +
            candidate.performance_score * candidate.performance_confidence * 0.5
        )
        if base_without_penalty > 0:
            penalty_impact_pct = (
                (base_without_penalty - candidate.raw_weight) / base_without_penalty
            )
            if penalty_impact_pct > 0:
                notes.append(f"Penalty reduced weight by {penalty_impact_pct:.0%}")

    # Add guardrail notes
    for guardrail in guardrail_result.guardrails_triggered:
        note = guardrail_result.notes[
            guardrail_result.guardrails_triggered.index(guardrail)
        ] if guardrail in guardrail_result.guardrails_triggered else None
        if note:
            notes.append(note)

    # Add weight change note if significant
    if guardrail_result.original_weight != guardrail_result.adjusted_weight:
        change = guardrail_result.adjusted_weight - guardrail_result.original_weight
        direction = "increased" if change > 0 else "decreased"
        notes.append(
            f"Weight {direction} by guardrails: "
            f"{guardrail_result.original_weight:.3f} → {guardrail_result.adjusted_weight:.3f}"
        )

    return SelectionExplanation(
        entity_type=candidate.entity_type,
        entity_key=candidate.entity_key,
        category=candidate.category,
        viral_score=candidate.viral_score,
        performance_score=candidate.performance_score,
        penalty_score=candidate.penalty_score,
        confidence=combined_confidence,
        final_weight=candidate.final_weight,
        decision_notes=notes,
        guardrails_applied=guardrail_result.guardrails_triggered,
        penalty_impact_pct=penalty_impact_pct,
        was_selected=was_selected,
        performance_samples=candidate.performance_samples,
        penalty_samples=candidate.penalty_samples,
    )


def format_decision_report(
    explanations: List[SelectionExplanation],
    session_id: str,
    execution_mode: str,
) -> str:
    """
    Format a human-readable decision report.

    Args:
        explanations: List of selection explanations
        session_id: Selection session ID
        execution_mode: "autonomous", "shadow", or "manual"

    Returns:
        Formatted report string
    """
    lines = [
        "=" * 70,
        f"AUTONOMOUS SELECTION DECISION REPORT",
        f"Session: {session_id} | Mode: {execution_mode.upper()}",
        f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}",
        "=" * 70,
        "",
    ]

    # Sort by final weight (descending)
    sorted_explanations = sorted(explanations, key=lambda e: -e.final_weight)

    # Add rank
    for i, exp in enumerate(sorted_explanations, 1):
        exp.selection_rank = i

    # Find selected
    selected = next((e for e in sorted_explanations if e.was_selected), None)

    if selected:
        lines.append(f"SELECTED: {selected.entity_key}")
        lines.append(f"  Final Weight: {selected.final_weight:.4f}")
        lines.append(f"  Confidence: {selected.confidence:.2%}")
        lines.append("")

    lines.append("ALL CANDIDATES (ranked by weight):")
    lines.append("-" * 70)

    for exp in sorted_explanations:
        marker = ">>> " if exp.was_selected else "    "
        lines.append(f"{marker}#{exp.selection_rank} {exp.entity_key}")
        lines.append(f"      Viral: {exp.viral_score:.3f} | "
                    f"Perf: {exp.performance_score:.3f} | "
                    f"Penalty: {-exp.penalty_score:.3f}")
        lines.append(f"      Final Weight: {exp.final_weight:.4f} | "
                    f"Confidence: {exp.confidence:.2%}")

        if exp.guardrails_applied:
            lines.append(f"      Guardrails: {', '.join(exp.guardrails_applied)}")

        if exp.decision_notes:
            for note in exp.decision_notes[:3]:  # Limit notes shown
                lines.append(f"      - {note}")

        lines.append("")

    # Summary
    lines.append("-" * 70)
    lines.append("SUMMARY:")

    total_with_penalty = sum(1 for e in explanations if e.penalty_score > 0)
    total_guardrailed = sum(1 for e in explanations if e.guardrails_applied)

    lines.append(f"  Total Candidates: {len(explanations)}")
    lines.append(f"  With Penalties: {total_with_penalty}")
    lines.append(f"  Guardrails Applied: {total_guardrailed}")

    if execution_mode == "shadow":
        lines.append("")
        lines.append("NOTE: Running in SHADOW MODE - selection not applied")

    lines.append("=" * 70)

    return "\n".join(lines)


def generate_weight_breakdown(
    viral: float,
    performance: float,
    perf_confidence: float,
    penalty: float,
    penalty_confidence: float,
    config_weights: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    Generate detailed weight breakdown for debugging.

    Args:
        viral: Viral score
        performance: Performance score
        perf_confidence: Performance confidence
        penalty: Penalty score
        penalty_confidence: Penalty confidence
        config_weights: Optional config weights

    Returns:
        Detailed breakdown dict
    """
    if config_weights is None:
        config_weights = {
            "viral_base": 0.3,
            "perf_blend": 0.5,
            "penalty_blend": 0.5,
        }

    viral_component = viral * config_weights["viral_base"]
    perf_component = performance * perf_confidence * config_weights["perf_blend"]
    penalty_component = penalty * penalty_confidence * config_weights["penalty_blend"]

    raw_weight = viral_component + perf_component - penalty_component
    final_weight = max(0.01, raw_weight)

    return {
        "components": {
            "viral": {
                "raw_score": viral,
                "weight": config_weights["viral_base"],
                "contribution": viral_component,
            },
            "performance": {
                "raw_score": performance,
                "confidence": perf_confidence,
                "weight": config_weights["perf_blend"],
                "contribution": perf_component,
            },
            "penalty": {
                "raw_score": penalty,
                "confidence": penalty_confidence,
                "weight": config_weights["penalty_blend"],
                "contribution": -penalty_component,
            },
        },
        "calculation": {
            "formula": "viral + performance - penalty",
            "raw_result": raw_weight,
            "final_weight": final_weight,
            "floor_applied": raw_weight < 0.01,
        },
    }


def _calculate_combined_confidence(
    perf_confidence: float,
    penalty_confidence: float,
    perf_samples: int,
    penalty_samples: int,
) -> float:
    """Calculate combined confidence from multiple sources."""
    if perf_samples == 0 and penalty_samples == 0:
        return 0.0

    total_samples = perf_samples + penalty_samples

    if total_samples == 0:
        return 0.0

    # Weight by sample count
    perf_weight = perf_samples / total_samples if total_samples > 0 else 0
    penalty_weight = penalty_samples / total_samples if total_samples > 0 else 0

    combined = perf_confidence * perf_weight + penalty_confidence * penalty_weight

    return combined


def explain_guardrail_trigger(
    guardrail: str,
    context: Dict[str, Any],
) -> str:
    """
    Generate human-readable explanation for guardrail trigger.

    Args:
        guardrail: Guardrail name
        context: Context data

    Returns:
        Explanation string
    """
    explanations = {
        "penalty_cap": (
            f"Penalty impact was capped at {context.get('max_impact', 15)}% "
            f"to prevent over-suppression"
        ),
        "exposure_guarantee": (
            f"Weight was boosted to ensure minimum {context.get('min_exposure', 5)}% "
            f"selection probability"
        ),
        "diversity_cap": (
            f"Weight was capped to prevent dominance "
            f"(max {context.get('max_dominance', 40)}%)"
        ),
        "temporal_smoothing": (
            f"Weight change was smoothed to prevent oscillation "
            f"(EMA alpha={context.get('alpha', 0.2)})"
        ),
    }

    return explanations.get(guardrail, f"Guardrail '{guardrail}' was triggered")
