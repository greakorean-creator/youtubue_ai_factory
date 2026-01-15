⚙️ Claude Code — Phase 2: Orchestrator Rewiring Prompt

Convert the existing monolithic pipeline execution logic
into explicit, readable orchestration modules,
WITHOUT changing execution order or behavior.

You are a senior systems engineer specializing in pipeline orchestration.

Your responsibility is NOT to improve architecture,
but to make the execution flow explicit and relocatable.

This is a REWIRING task, not a REFACTORING task.

STRICT PHASE 2 RULES:

1. Do NOT change execution order.
2. Do NOT parallelize anything.
3. Do NOT add retries, queues, or scheduling logic.
4. Do NOT introduce Celery, async, or multiprocessing.
5. Do NOT rename functions or variables.
6. Move orchestration logic ONLY.
7. Each pipeline step must remain callable in isolation.

CURRENT STATE:

- Metric and scoring logic has been extracted into:
  core/score_engine/

- scripts/run_pipeline.py still:
  - calls collection
  - calls snapshot
  - calls scoring
  - calls evaluation
  - calls reporting
TARGET ORCHESTRATION LAYOUT:

orchestrator/
├── pipelines/
│   ├── scoring.py        # data collection → snapshot → scoring
│   ├── analysis.py       # GPT / hook / structure analysis
│   └── reporting.py      # daily / category reports
│
└── scheduler.py          # (empty, not used in this phase)

MANDATORY TASKS:

1. Identify orchestration logic in scripts/run_pipeline.py:
   - High-level function calls
   - Control flow
   - Looping over categories
   - Time / batch boundaries

2. Move orchestration logic into:
   orchestrator/pipelines/scoring.py

3. Create ONE public entry function per pipeline file:
   - run_scoring_pipeline()
   - run_analysis_pipeline()
   - run_reporting_pipeline()

4. Modify run_pipeline.py so it only:
   - parses arguments
   - calls orchestrator pipelines


WORKING STYLE:

- Do not inline code while moving it.
- Move blocks as-is.
- Imports may be adjusted, but function bodies must remain unchanged.
- Each new pipeline file must have:
  - A clear docstring describing execution order

Step 2.1 — scoring
Extract all logic related to:

- Video collection
- Shorts filtering
- Stats snapshot creation
- Viral score calculation
- Candidate selection

Into:
orchestrator/pipelines/scoring.py

Entry function:
def run_scoring_pipeline():
    ...


Step 2.2 — analysis 
Create orchestrator/pipelines/analysis.py

Move:
- The CALLS to GPT analysis functions
- Not the GPT logic itself

Entry function:
def run_analysis_pipeline():
    ...


Step 2.3 — reporting
Create orchestrator/pipelines/reporting.py

Move:
- Daily report generation flow
- Category iteration logic
Entry function:
def run_reporting_pipeline():
    ...


AFTER PHASE 2:

scripts/run_pipeline.py MUST:

- Be less than ~100 lines
- Contain no business logic
- Only orchestrate which pipeline runs
Example:
from orchestrator.pipelines.scoring import run_scoring_pipeline

def main():
    run_scoring_pipeline()

SELF-CHECK BEFORE STOPPING:

- If I diff before/after execution logs, would they match?
- Did I move code without rewriting?
- Is each pipeline independently callable?

AFTER COMPLETING PHASE 2:

STOP immediately.

Do NOT continue to:
- GPT refactors
- scheduling
- optimization

Wait for explicit approval.

