Phase 7 – Fully Autonomous Selector (Penalty-Aware Selection Engine)
Development Request (Implementation Contract)
1. Purpose

Phase 7 introduces the Fully Autonomous Selector, enabling the system to automatically choose
Structure / Hook / Title patterns by balancing:

Positive performance signals (Phase 6)

Negative failure signals (Phase 4.5)

Confidence & data reliability

Long-term system stability

This phase marks the transition from human-guided optimization
to self-regulating creative selection.

2. Strategic Principles (NON-NEGOTIABLE)

Penalty-aware, not penalty-driven
Penalties reduce probability, never hard-ban entities.

Stability over short-term gains
Prevent oscillation, overfitting, and collapse.

Explainability-first
Every selection must be decomposable and auditable.

Gradual autonomy
Phase 7 must support partial rollout and safe rollback.

3. Scope
IN SCOPE

Selector weight computation logic

Penalty integration into selection

Confidence-aware blending

Guardrails and safety limits

Selection diagnostics & reasoning output

OUT OF SCOPE

Prompt changes

GPT generation logic

Failure detection logic

UI / dashboard implementation

New performance metrics

4. Selector Weight Model
4.1 Base Formula (Conceptual)
final_weight =
  viral_score
+ performance_score × performance_confidence
- penalty_score × penalty_confidence × penalty_factor


penalty_factor must be dynamically scaled by data reliability

Penalty influence must be capped per execution window

4.2 Confidence Blending Rules

Penalty impact MUST be attenuated when:

Sample count < minimum threshold

High variance detected

Recency confidence is low

Example:

effective_penalty =
  penalty_score × min(confidence, MAX_CONFIDENCE_CAP)

5. Guardrails (MANDATORY)
5.1 Hard Constraints

Maximum penalty impact per run (e.g. ≤15%)

Minimum exposure guarantee per entity class

No entity may be excluded solely due to penalty

5.2 Temporal Smoothing

EMA smoothing on selector weights

Cooldown window for large weight shifts

5.3 Diversity Protection

Prevent dominance by a single structure or hook

Enforce exploration quota (ε-greedy or softmax floor)

6. Autonomous Selector Engine
Responsibilities

Fetch performance scores (Phase 6)

Fetch penalty scores (Phase 4.5)

Compute blended selection weights

Return ranked candidates with explanations

Explicitly NOT Responsible For

Content generation

Performance metric persistence

Feedback pipeline execution

7. Explainability Output (REQUIRED)

Every selection decision must emit a structured explanation:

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

8. Rollout Controls

Phase 7 MUST support:

ENABLE_AUTONOMOUS_SELECTOR (default: FALSE)

penalty_blend_ratio (0.0–1.0)

Category-level enable / disable

Shadow-mode execution (compute without applying)

9. Failure Modes to Prevent (Explicit Tests Required)

Rapid oscillation between patterns

Permanent suppression of new entities

Feedback amplification loops

Single-video over-penalization

10. Success Criteria

Selector behavior remains stable over time

Penalties influence selection gradually

Human reviewers can explain every decision

System recovers from temporary failures

Disabling Phase 7 fully reverts to Phase 6 behavior

11. Deliverables

Selector blending implementation

Autonomous weighting unit tests

Configuration flags

Inline documentation

No breaking changes to existing pipelines

12. STOP CONDITION

⚠️ DO NOT:

Enable Phase 7 by default

Remove human override capability

Introduce hard exclusion rules

This phase must be safe, reversible, and explainable.

End of Phase 7 Development Request