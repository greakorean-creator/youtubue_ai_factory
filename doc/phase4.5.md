# Phase 4.5: Quality & Learning Loop (Failure-Aware Feedback Engine)

## Objective

Introduce a **failure-aware learning layer** that complements Phase 6’s
performance-based optimization by:

- Capturing structured failure signals
- Attributing failures to structure / hook / title units
- Updating *penalty scores* without directly affecting generation
- Preparing the system for autonomous self-correction

⚠️ This phase MUST NOT directly influence generation or selector behavior.
All outputs are stored, logged, and observed only.

---

## Core Design Principles

1. **Read-only to generation**
   - No selector weight changes
   - No score blending
   - No generation rejection

2. **Failure is first-class data**
   - Failures are explicit, typed, and attributable

3. **Explainability over optimization**
   - Every penalty must be explainable per video

4. **Dormant by default**
   - System is implemented but disabled via config flag

---

## Scope of Phase 4.5

### IN SCOPE
- Failure signal extraction
- Failure attribution logic
- Penalty score computation
- Failure audit logging
- Human-readable diagnostics

### OUT OF SCOPE
- Selector modification
- Automatic generation correction
- Prompt rewriting
- Autonomous disabling of patterns

---

## Failure Signals to Capture

### Performance-Based Failures
- Low CTR (below category baseline)
- Early retention drop (first 3–5 seconds)
- Low watch ratio
- Velocity stall after initial spike

### Structural Failures
- Hook mismatch (title vs hook inconsistency)
- Overlong hook duration
- Missing CTA where expected

### Pattern-Level Failures
- Title pattern fatigue
- Hook overuse saturation
- Structure over-representation

---

## Proposed Database Models

### FailureEvent
- video_id
- failure_type
- severity (0–1)
- detected_at
- metrics_snapshot

### FailureAttribution
- video_id
- structure_id
- hook_type
- title_pattern
- credit (negative weight)
- confidence

### PenaltyScore
- entity_type (structure/hook/title)
- entity_id
- penalty_score
- sample_count
- last_updated

---

## Core Modules to Implement

### core/feedback/

#### failure_detection.py
- Detects failure signals from performance snapshots
- Outputs normalized failure events

#### failure_attribution.py
- Maps failures to structure/hook/title units
- Supports partial attribution (not 100% blame)

#### penalty_update.py
- EMA-based penalty accumulation
- Confidence-aware penalty scaling
- Hard caps to prevent runaway penalties

#### diagnostics.py
- Generates human-readable explanations:
  - "This hook type underperforms due to early retention drop"

---

## Orchestration Layer

### orchestrator/pipelines/failure_feedback.py

Pipeline Steps:
1. Fetch eligible videos (uploaded & measured)
2. Detect failures
3. Attribute failures
4. Update penalty scores
5. Log all actions

⚠️ This pipeline must be **explicitly triggered** and disabled by default.

---

## Configuration Flags

```python
ENABLE_FAILURE_FEEDBACK = False
MIN_FAILURE_SAMPLES = 5
MAX_PENALTY_PER_UPDATE = 0.05
Success Criteria
Failures are consistently detected and logged

Attribution results are explainable per video

Penalty scores stabilize (no oscillation)

No impact on generation output

Human reviewers can clearly understand:
“What failed and why?”

Explicit Non-Goals
This phase does NOT improve performance immediately

This phase does NOT change content generation

This phase exists to make future self-correction safe

Rationale
Phase 6 optimizes what works.
Phase 4.5 teaches the system what to avoid.

Only when both exist can the AI system
move from optimization → understanding → self-improvement.