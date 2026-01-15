
# Phase 5 Development Request
## Generation Interface (Structure × Hook × Topic → Title → Script)

---

## 1. Purpose

Phase 5 introduces the **Generation Interface**, the layer where analyzed intelligence is transformed into **new, original YouTube Shorts content**.

This phase does NOT upload videos.
It generates **high-quality content candidates** (titles + scripts) based on:
- Proven **structures**
- High-performing **hook types**
- Actively trending **topics**

This document defines the **implementation contract** for Phase 5.

---

## 2. Strategic Role of Phase 5

> **Phase 4 answers: “Why did this work?”**  
> **Phase 5 answers: “What should we create next?”**

Phase 5 is where:
- Creativity becomes **systematic**
- Guesswork is replaced by **probability-weighted selection**
- AI shifts from analysis → creation

---

## 3. Core Design Principles

1. **Generation is constrained, not free-form**
2. **Structure and Hook are learning assets**
3. **Topic is statistical, not learned**
4. **Selection precedes generation**
5. **Multiple candidates > single output**
6. **Human-in-the-loop initially**

---

## 4. High-Level Flow

```
[Analysis Results]
      ↓
[Structure Selection]
      ↓
[Hook Type Selection]
      ↓
[Topic Selection]
      ↓
[Title Generation]
      ↓
[Script Generation]
      ↓
[Candidate Storage]
```

---

## 5. Input Assets

### 5.1 Structure
- Source: Phase 4 (ScriptStructure)
- Scope: category-specific
- Properties:
  - Section count
  - Hook duration
  - Transition cadence
  - CTA placement

### 5.2 Hook Type
- Source: Phase 4 (HookClassification)
- Scope: category-specific
- Properties:
  - Curiosity / Shock / Promise / Authority
  - Opening sentence style
  - Time-to-payoff

### 5.3 Topic
- Source: statistical aggregation
- Scope: category + time window
- Properties:
  - Trend strength
  - Freshness
  - Saturation level

Topic does NOT receive learning weights.

---

## 6. Selection Logic

### 6.1 Structure Selection
- Ranked by historical performance
- Weighted by recent success
- Selected probabilistically, not deterministically

### 6.2 Hook Selection
- Ranked by early-retention proxy
- Penalized for overuse
- Encourages controlled exploration

### 6.3 Topic Selection
- Filtered by trend score
- Decayed by age
- Avoids repetition

---

## 7. Generation Stages

### Stage 1: Title Generation
Inputs:
- Selected structure
- Selected hook type
- Selected topic

Output:
- 3–5 title candidates
- Each title mapped to:
  - Hook intent
  - Curiosity promise

Rules:
- Title must align with hook
- Title must imply payoff within 3 seconds

---

### Stage 2: Script Generation
Inputs:
- Selected title
- Selected structure
- Selected hook type

Output:
- Full short-form script
- Section-aligned
- Hook explicitly defined
- CTA preserved

Rules:
- Script must follow structure exactly
- Hook must match selected hook type
- No topic drift

---

## 8. Prompt Injection Strategy

Prompts must receive:
- Structure schema
- Hook constraints
- Topic context
- Explicit output format contract

Generation prompts MUST NOT:
- Discover structure
- Invent hook types
- Optimize freely

---

## 9. Failure Detection

Automatic rejection if:
- Output violates structure schema
- Hook missing or delayed
- Title-script mismatch
- JSON or format invalid

Rejected generations are logged.

---

## 10. Data Storage Model

### CandidateContent
- category
- structure_id
- hook_type
- topic
- title
- script
- generation_score (pre-publish)
- created_at

No performance learning yet.

---

## 11. Orchestrator Responsibilities

File:
```
orchestrator/generation/generator.py
```

Responsibilities:
- Asset selection
- Prompt execution
- Validation
- Candidate persistence

Explicitly excluded:
- Scoring logic
- Analysis logic
- Upload logic

---

## 12. Success Criteria

Phase 5 is complete when:
- Multiple content candidates are generated per run
- Every output maps to known structure + hook
- Generation is repeatable and explainable
- Human can review and approve candidates
- No free-form GPT creativity leakage

---

## 13. Strategic Meaning

Phase 5 marks the transition from:
> **“We analyze what works”**  
to  
> **“We systematically create what should work next.”**

This is the foundation of scalable content automation.

---
