
# Phase 4 Development Request
## Analysis Pipeline Implementation (Score → Whisper → GPT → Storage)

---

## 1. Purpose

Phase 4 defines the **Analysis Pipeline**, the first stage where AI intelligence is selectively applied.
The goal is to analyze only **high-potential YouTube Shorts**, minimizing cost while maximizing insight quality.

This phase connects:
- Existing **Score Engine**
- **Whisper transcription**
- **GPT-based analysis (Hook / Structure / Pattern)**
- Persistent storage for downstream generation and learning

This document serves as a **development request and implementation contract**.

---

## 2. Core Design Principles

1. **Score-first selection**
   - AI analysis is applied only to videos with high Viral Score.
2. **Separation of concerns**
   - `core/analysis`: GPT logic, prompts, parsing only
   - `orchestrator`: execution order, batching, retries, DB writes
3. **Cost-aware orchestration**
   - Whisper and GPT are treated as expensive resources.
4. **Idempotency**
   - Transcription and analysis results must be reusable.
5. **Failure tolerance**
   - Partial failures must not break the pipeline.

---

## 3. Pipeline Overview

```
[Score Engine Output]
        ↓
[Top-N Candidate Selection]
        ↓
[Whisper Transcription]
        ↓
[GPT Analysis]
  ├─ Hook Analysis (per video)
  ├─ Structure Analysis (per video)
  └─ Pattern Aggregation (per category/day)
        ↓
[Database Storage]
```

---

## 4. Candidate Selection Logic

### Input
- Videos already scored by Viral Score Engine

### Selection Rules
- `viral_score >= SCORE_THRESHOLD`
- Order by `viral_score DESC`
- Limit by `TOP_N` per category

### Recommended Defaults
| Parameter | Value |
|---------|-------|
| SCORE_THRESHOLD | 70 |
| TOP_N | 5–15 per category |

Purpose:
- Reduce GPT/Whisper cost
- Focus analysis on proven high-potential videos

---

## 5. Whisper Transcription Stage

### Role
Convert audio → transcript before any GPT analysis.

### Rules
- Whisper runs **only if transcript does not exist**
- Transcripts are stored and reused

### Storage Fields
- `video_id`
- `language`
- `transcript_text`
- `confidence`
- `created_at`

### Retry Policy
- Max retries: 2
- On failure: mark status `FAILED_WHISPER`

---

## 6. GPT Analysis Stages

### 6.1 Hook Analysis
- Input: transcript
- Output: HookClassification
- Scope: per video
- Focus: first 1–3 seconds survival logic

### 6.2 Structure Analysis
- Input: transcript
- Output: ScriptStructure
- Scope: per video
- Focus: pacing, sections, CTA placement

### 6.3 Pattern Aggregation
- Input: multiple videos (same category, same day)
- Output: PatternAggregation
- Scope: category/day
- Focus: collective winning patterns

---

## 7. Execution Order

1. Select candidates by score
2. Ensure transcript (Whisper)
3. Run Hook analysis
4. Run Structure analysis
5. Aggregate patterns per category/day
6. Persist all results

This order must not be changed.

---

## 8. Orchestrator Responsibilities

File:
```
orchestrator/pipelines/analysis.py
```

Responsibilities:
- Fetch candidates
- Control execution order
- Handle retries
- Write results to DB
- Track analysis status

Explicitly **NOT allowed**:
- GPT prompt definitions
- Response parsing logic
- Direct model instructions

---

## 9. Failure Handling Strategy

### Whisper Failures
- Retry up to 2 times
- Store failure state
- Eligible for retry in next run

### GPT Failures
Failure types:
- JSON parse errors
- Invalid format
- Timeout
- Rate limit

Handling:
- Retry up to 2 times
- If still failing:
  - Mark status `FAILED_GPT`
  - Do NOT modify Viral Score

Principle:
> Viral Score is truth. GPT analysis is hypothesis.

---

## 10. Cost Control Mechanisms

| Control | Effect |
|------|-------|
| Score threshold | Eliminates low-value videos |
| TOP_N limit | Caps GPT usage |
| Transcript caching | Avoids repeated Whisper calls |
| Pattern aggregation | Reduces GPT calls |

---

## 11. Data Ownership Model

| Output | Ownership |
|------|-----------|
| Hook analysis | Video |
| Structure analysis | Video |
| Pattern aggregation | Category + Date |
| Topics | Statistical only (non-learning) |

Structure and Hook outputs are **learning assets**.

---

## 12. Deliverables

### Required Code
- `orchestrator/pipelines/analysis.py` (fully implemented)
- DB persistence logic for:
  - transcripts
  - hook results
  - structure results
  - pattern results

### Required Guarantees
- Deterministic execution order
- Idempotent retries
- No GPT logic outside `core/analysis`

---

## 13. Success Criteria

Phase 4 is complete when:
- High-score videos are automatically analyzed
- Whisper + GPT run only when necessary
- Analysis results are queryable
- Pipeline survives partial failures
- No increase in GPT cost without score justification

---

## 14. Strategic Meaning

Phase 4 establishes:
> **When the system is allowed to think.**

All future content generation, experimentation, and learning loops depend on this pipeline.

---
