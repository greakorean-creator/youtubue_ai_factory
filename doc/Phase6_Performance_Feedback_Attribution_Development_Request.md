# Phase 6: Performance Feedback & Attribution Engine
## Development Request Document

---

## 1. Purpose

Phase 6 introduces the **Performance Feedback & Attribution Engine**, whose goal is to close the loop between
*generated content* and *real-world performance*.

This phase enables the system to **learn automatically** from upload results by attributing performance outcomes
to:
- Structure
- Hook Type
- Title Pattern

and continuously updating their respective scores.

This transforms the system from a *static generator* into a **self-optimizing content engine**.

---

## 2. Strategic Context

Up to Phase 5, the system can:
- Discover high-performing Shorts (Score Engine)
- Analyze patterns (Analysis Pipeline)
- Generate explainable content candidates (Generation Interface)

However, without Phase 6:
- Success remains observational, not causal
- Manual intuition is still required
- Scaling beyond human review becomes impossible

Phase 6 establishes **data-driven creative attribution**.

---

## 3. Core Questions This Phase Answers

1. Which **structure templates** actually perform better after upload?
2. Which **hook types** retain viewers in the first 3 seconds?
3. Which **title patterns** successfully trigger initial clicks?
4. How should future generations be biased based on real outcomes?

---

## 4. High-Level Architecture

```
[Uploaded Video Performance Data]
            ↓
[Performance Metrics Normalization]
            ↓
[Attribution Engine]
   ├─ Structure Attribution
   ├─ Hook Attribution
   └─ Title Attribution
            ↓
[Score Update Engine]
            ↓
[Generation Selector Weight Updates]
```

---

## 5. Input Data Sources

### 5.1 Upload Performance Metrics
Collected periodically (e.g., 24h / 48h / 72h):
- Views
- View Velocity (VPH)
- Average View Duration
- Retention @ 3s
- Likes / Comments / Shares

### 5.2 Generation Metadata
From `candidate_contents`:
- structure_template
- hook_type
- title
- topic
- generation_score
- category

---

## 6. Attribution Model (Conceptual)

### 6.1 Normalized Performance Score (NPS)

Each uploaded video receives a normalized score:

```
NPS = w1 * retention_3s
    + w2 * avg_watch_ratio
    + w3 * engagement_rate
    + w4 * view_acceleration
```

Weights are configurable per category.

---

### 6.2 Attribution Weights

Default attribution split:

- Structure: 40%
- Hook: 40%
- Title: 20%

This reflects:
- Hook = survival
- Structure = retention
- Title = entry trigger

---

### 6.3 Credit Assignment

For a video with performance score `NPS`:

```
structure_credit = NPS * 0.4
hook_credit      = NPS * 0.4
title_credit     = NPS * 0.2
```

Credits are accumulated per entity over time.

---

## 7. Database Changes

### 7.1 New Tables

#### structure_scores
- category
- structure_template
- score
- confidence
- sample_count
- last_updated

#### hook_scores
- category
- hook_type
- score
- confidence
- sample_count
- last_updated

#### title_pattern_scores
- category
- pattern_signature
- score
- confidence
- sample_count
- last_updated

---

### 7.2 Performance Log Table

#### video_performance_snapshots
- video_id
- hours_since_upload
- views
- retention_3s
- avg_watch_ratio
- engagement_rate
- created_at

---

## 8. Orchestrator Responsibilities

### New Pipeline: `feedback.py`

Steps:
1. Fetch uploaded videos with generation metadata
2. Pull latest performance metrics
3. Compute NPS
4. Run attribution calculations
5. Update score tables
6. Log confidence/sample growth

This pipeline must be:
- Idempotent
- Safe to re-run
- Category-isolated

---

## 9. Score Update Rules

- Use **EMA (Exponential Moving Average)** for updates
- Penalize entities with low sample size
- Apply decay to stale entities
- Cap score changes per cycle to prevent oscillation

---

## 10. Human-in-the-Loop (Optional)

Initially:
- Human review dashboard reads from attribution tables
- Manual overrides allowed (flag only, not edit)

Later:
- Fully autonomous updates once confidence threshold is met

---

## 11. Failure & Safety Rules

- No updates if performance data incomplete
- No attribution if upload metadata missing
- Outlier detection to prevent single-viral skew

---

## 12. Success Criteria

- System automatically biases generation toward proven structures/hooks
- Poor-performing patterns decay naturally
- Attribution is explainable per video
- No manual tuning required after stabilization

---

## 13. Out of Scope (This Phase)

- UI dashboard
- A/B traffic routing logic
- Multi-platform attribution (TikTok, Reels)

---

## 14. Final Outcome

After Phase 6, the system becomes:

> **A closed-loop, self-improving content factory**
where creative decisions are continuously optimized by real audience behavior.
