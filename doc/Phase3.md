# Phase 3 — GPT Analysis Logic Separation
Claude Code Refactoring Instruction

---

## 🎯 Phase 3 Goal

Separate all GPT-based analysis logic from orchestration and data pipelines  
into a dedicated, reusable **core analysis layer**, without changing behavior.

> This phase is about **boundary clarity**, not optimization.

---

## 0️⃣ Role Definition (Claude Code)

You are a senior AI systems engineer.

Your task is to extract GPT-related analysis logic into dedicated modules,
while preserving exact execution behavior and outputs.

This is a **logic relocation task**, not a refactor or redesign.

---

## 1️⃣ Absolute Rules (Non-Negotiable)

# Phase 3 — GPT Analysis Logic Separation
Claude Code Refactoring Instruction

---

## 🎯 Phase 3 Goal

Separate all GPT-based analysis logic from orchestration and data pipelines  
into a dedicated, reusable **core analysis layer**, without changing behavior.

> This phase is about **boundary clarity**, not optimization.

---

## 0️⃣ Role Definition (Claude Code)

You are a senior AI systems engineer.

Your task is to extract GPT-related analysis logic into dedicated modules,
while preserving exact execution behavior and outputs.

This is a **logic relocation task**, not a refactor or redesign.

---

## 1️⃣ Absolute Rules (Non-Negotiable)

STRICT RULES:

Do NOT change GPT prompts.

Do NOT change prompt parameters, model names, or temperature.

Do NOT change output parsing logic.

Do NOT combine or split GPT calls.

Do NOT introduce retries, fallbacks, or validation.

Move code verbatim unless import paths must change.

If unsure whether logic is "analysis" or "orchestration" — STOP and ASK.


---

## 2️⃣ Current State (Context Lock)

CURRENT STATE:

Phase 1 completed:

core/score_engine contains all pure scoring logic

Phase 2 completed:

orchestrator/pipelines contains pipeline execution flow

run_pipeline.py is a thin entry-point

GPT logic is still mixed inside:

pipeline functions

analyzer classes

report generation code


---

## 3️⃣ Target Architecture (This Is the Correct Structure)

core/
├── analysis/
│ ├── hook.py # Hook extraction & classification
│ ├── structure.py # Script / structure analysis
│ ├── pattern.py # Cross-video pattern aggregation
│ └── prompts/
│ ├── hook.md
│ ├── structure.md
│ └── pattern.md


📌 **Important boundary rule**

- `core/analysis/*`  
  → Contains GPT calls + prompt logic + parsing

- `orchestrator/*`  
  → Calls analysis functions, but never contains GPT logic

---

## 4️⃣ What Qualifies as “GPT Analysis Logic”

Move ONLY code that does at least one of the following:

- Calls OpenAI / GPT / LLM APIs
- Defines GPT prompts (strings or templates)
- Parses GPT responses into structured data
- Performs classification, extraction, or summarization via GPT

Do NOT move:

- DB queries
- Iteration / batching logic
- Scheduling or timing logic
- Score calculation or filtering logic

---

## 5️⃣ Mandatory Extraction Tasks

### 🔹 Task 3.1 — Hook Analysis

Extract logic that:

Analyzes first 1–3 seconds

Classifies hook type

Extracts hook wording or intent
Move into:
core/analysis/hook.py

Public interface:
```python
def analyze_hook(video_data) -> dict:
    ...
Task 3.2 — Structure Analysis
Extract logic that:
- Analyzes script structure
- Detects segment counts
- Identifies CTA placement

Move into:
core/analysis/structure.py
Public interface:
def analyze_structure(video_data) -> dict:
    ...


🔹 Task 3.3 — Pattern Aggregation
Extract logic that:
- Aggregates multiple GPT analyses
- Produces frequency-based summaries
- Generates pattern-level insights


Move into:

core/analysis/pattern.py


Public interface:

def aggregate_patterns(analysis_results) -> dict:
    ...

6️⃣ Prompt Separation Requirement
ALL GPT PROMPTS MUST:

- Be moved into core/analysis/prompts/
- Be stored as raw text (.md or .txt)
- Be loaded by analysis functions


Example:

with open("core/analysis/prompts/hook.md") as f:
    prompt = f.read()


❌ Do NOT inline prompts inside Python functions.

7️⃣ Orchestrator Responsibility After Phase 3

After this phase:

Orchestrator code must:

Pass data into analysis functions

Store returned results

Handle iteration and batching

Orchestrator must NOT:

Know prompt contents

Parse GPT responses

Perform any interpretation

8️⃣ Execution Order (MANDATORY)
EXECUTION SEQUENCE:

1. Identify GPT-related code blocks
2. List them with source file and line numbers
3. Propose destination module for each
4. Wait for confirmation
5. Move code verbatim
6. Adjust imports only


❗ Do NOT move code before confirmation.

9️⃣ Validation Checklist (Claude Must Self-Check)

Before stopping, confirm:

GPT outputs remain byte-identical

Prompt text is unchanged

Parsing logic is unchanged

Orchestrator still produces same logs

🔴 STOP CONDITION
After completing Phase 3:

STOP IMMEDIATELY.

Do NOT proceed to:
- Prompt optimization
- Retry logic
- Generation pipeline
- Attribution scoring

Wait for explicit approval.

