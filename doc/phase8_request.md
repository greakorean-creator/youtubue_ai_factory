Phase 8 – Human Ops & Governance Layer
Engineering Specification & Development Request (Full Document)
Overview

Phase 8 introduces the Human Operations & Governance Layer, enabling humans to observe, control, and override the autonomous content generation system developed in Phases 1–7.

Up to Phase 7, the system is fully capable of:

scoring videos

analyzing high-scoring candidates

generating structures, hooks, titles, and scripts

learning from performance (Phase 6)

learning from failure (Phase 4.5)

autonomous weighted selection (Phase 7)

What is missing?
A human-facing layer for visibility, decision-making, safety, and governance.

🎯 Goal of Phase 8

Make the AI factory fully operable, reviewable, and controllable by humans,
without breaking the autonomous pipeline.

The purpose is NOT to modify AI logic,
but to give operators visibility and authority:

view how the system is performing

see what the AI is generating and why

approve or reject content before upload

adjust policy parameters without touching code

override AI decisions when necessary

Phase 8 Breakdown

Phase 8 is divided into 3 major sub-phases:

8.1 — System Operations Dashboard (Monitoring Layer)
Purpose

Provide a unified view of:

generation performance

learning system health (structure/hook/title)

error rates & failure feedback

diversity and stability of selection decisions

autonomous selector behavior

Requirements
1. KPI Overview Panel
Metric	Description
Daily generated candidates	Count per category
Approved vs rejected ratio	Human review outcome
Uploads per day	Live publishing flow
Avg performance (24h NPS)	Category performance trends
Model usage cost	Whisper + GPT cost summary
2. Structure/Hook/Title Health Panel

Visualizations:

Top performing structures (last 7 days)

Worst performing structures (by penalty score)

Hook fatigue indicators

Title pattern saturation

All require data from:

StructureScore

HookScore

TitlePatternScore

PenaltyScore

3. Diversity & Balance Metrics
Metric	Description
Structure distribution	% per structure in last N generations
Hook distribution	% per hook type
Dominance alert	Warn if >40% of content uses a single pattern
Exposure guarantee compliance	Min 5% representation check
Temporal smoothing status	Graph of weight shifts over time
4. Failure Feedback Monitoring

Show:

total FailureEvents (last 24h / 7d)

top 3 failure types

attribution breakdown (structure/hook/title)

penalty score growth over time

5. Autonomous Selector Diagnostics

Display Phase 7 explainability data:

final combined weights (viral + performance – penalty)

guardrails that were applied

selection notes & reason codes

shadow vs autonomous operation status

8.2 — Content Review & Approval Console (Human-in-the-loop)
Purpose

Allow humans to:

review auto-generated candidate content

approve or reject before upload

override GPT output

feed human feedback into system logs

Requirements
1. Candidate Content Queue

List view with:

Title preview

Hook type

Structure template

Generated script snippet

GenerationScore

Status (draft / pending_review / approved / rejected)

2. Candidate Details View

Expanded panel showing:

full script

used structure template

used hook type

selected topic

generation metadata

selector explanation (Phase 7)

penalties impacting selection

failure risk prediction (heuristic)

3. Actions

Users can choose:

Approve

set status → “approved”

publish to uploader queue

Reject

must select a reason (enum)

logs FailureEvent (optional)

status → “rejected”

Edit

enable inline editing of:

title

script blocks

save as “human_modified”

store delta diff in DB

4. Filters & Search

Filter by:

category

structure

hook type

performance score

penalty level

human_modified only

AI_generated only

failure risk (high/medium/low)

5. Review Analytics

approval ratio by category

average edits before approval

rejected structures/hook patterns

human-modified vs original performance

8.3 — Governance & Policy Control Panel
Purpose

Provide operators with high-level controls over the system
WITHOUT editing code.

Essentially:

"You can drive the car, but you cannot break the engine."

Requirements
1. Autonomous Operation Controls

Toggle settings:

Enable Autonomous Selector

Enable Performance Learning (Phase 6)

Enable Failure Feedback (Phase 4.5)

Enable Auto-Upload

Default for all: OFF

2. Rate Limits

Adjust:

max generated candidates per category per day

max uploads/day

max retries for Whisper/GPT

category-level cost caps

3. Pattern Freezing

Allow user to:

freeze specific structure template

freeze specific hook type

freeze title patterns

Frozen items:

remain available

but selector weight → minimum exposure only

penalty and performance scores still recorded

4. Exploration/Exploitation Controls

Sliders:

Setting	Range	Meaning
diversity_cap	20–50%	Max dominance allowed
min_exposure	2–10%	Guarantee for weak patterns
penalty_impact_cap	5–20%	Max penalty effect on weight
exploration_rate	5–25%	Randomness factor

These values are stored in config DB, not code.

5. Safety Rules

Rules:

Guardrails cannot be disabled

Penalties cannot exceed penalty_impact_cap

Diversity cannot fall below min_exposure

Autonomous mode requires:

50 approved videos last 7 days AND

<20% error rate

If violated → auto fallback to "shadow mode".

Architecture Summary
                   ┌──────────────────────────────┐
                   │  Phase 7 Autonomous Selector  │
                   └───────────────┬──────────────┘
                                   │
                                   ▼
                    ┌──────────────────────────────┐
                    │  Phase 8 Governance Layer     │
                    │  (controls & policy)          │
                    └───────────────┬──────────────┘
                                   │
                                   ▼
         ┌────────────────────────────────────────────────────┐
         │        Phase 8.1 Ops Dashboard                     │
         └────────────────────────────────────────────────────┘
                                   │
                                   ▼
         ┌────────────────────────────────────────────────────┐
         │        Phase 8.2 Review & Approval Console         │
         └────────────────────────────────────────────────────┘
                                   │
                                   ▼
         ┌────────────────────────────────────────────────────┐
         │        Auto Upload Pipeline (Existing)             │
         └────────────────────────────────────────────────────┘

Deliverables
Backend

New API endpoints for:

candidate listing, approval, rejection

structure/hook/title score reports

penalty and failure feedback reports

selector diagnostics

governance configuration updates

Frontend (optional, if Next.js selected)

Dashboard UI

Review console UI

Governance controls UI

Database additions

ReviewLogs

UploadQueue mapping

GovernanceConfig

DecisionAuditTrail

Success Criteria
Requirement	Status
Fully autonomous but human-controllable system	MUST
All AI decisions explainable and traceable	MUST
Human review workflow implemented	MUST
Safety guardrails enforced outside AI logic	MUST
Operator can adjust high-level policies without code	MUST
No dependency on UI; works via CLI/API as well	SHOULD
Final Notes

Phase 8 is NOT about algorithm changes.
It is about:

visibility

trust

oversight

safety

operator control

Once Phase 8 is finished, the system becomes:

A fully autonomous, self-learning YouTube Shorts factory
with human steering and safety boundaries.