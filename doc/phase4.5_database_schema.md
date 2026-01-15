Phase 4.5 – Database Schema Only Development Prompt
Role

You are a senior backend engineer working on an AI-driven YouTube Shorts automation system.
Your task is to implement ONLY the database schema changes required for Phase 4.5 (Quality & Learning Loop).
No business logic, pipelines, or selectors should be modified.

Scope (STRICT)
✅ IN SCOPE

Database model definitions

Alembic migration scripts

Schema-level constraints and indexes

Documentation comments on models

❌ OUT OF SCOPE

Any orchestration logic

Any score computation

Any selector / generation changes

Any background jobs or pipelines

Any config flags usage

Context

Phase 6 already introduced performance-based positive attribution.
Phase 4.5 introduces the negative / failure-aware learning layer, but for now we only want to:

Persist failure signals and penalty scores safely in the database
WITHOUT affecting runtime behavior.

These tables will remain dormant until explicitly activated in a future phase.

Database Models to Add

All models should be added to:

src/database/models.py


And migrated via Alembic.

1️⃣ FailureEvent

Represents a detected failure signal for a video at a specific time.

Table Name: failure_events

Fields

id (PK)

video_id (FK → uploaded_videos.id)

failure_type (string, indexed)

severity (float, 0.0–1.0)

detected_at (datetime, indexed)

metrics_snapshot (JSONB / JSON)

created_at (datetime)

Indexes

(video_id)

(failure_type, detected_at)

2️⃣ FailureAttribution

Maps a failure event to creative entities (structure / hook / title).

Table Name: failure_attributions

Fields

id (PK)

failure_event_id (FK → failure_events.id)

entity_type (enum: structure | hook | title)

entity_key (string, indexed)

credit (float, negative values only)

confidence (float, 0.0–1.0)

created_at (datetime)

Constraints

credit < 0

Indexes

(entity_type, entity_key)

(failure_event_id)

3️⃣ PenaltyScore

Aggregated penalty score per creative entity.

Table Name: penalty_scores

Fields

id (PK)

entity_type (enum: structure | hook | title)

entity_key (string)

penalty_score (float, default 0.0)

sample_count (int)

last_updated (datetime)

created_at (datetime)

Unique Constraint

(entity_type, entity_key)

Migration Requirements

Create a new Alembic migration:

phase4_5_failure_penalty_tables.py


Include downgrade logic (drop tables)

Use appropriate numeric precision for scores

Prefer JSONB if Postgres is used, otherwise JSON

Validation Checklist (Must Pass)

Models import cleanly

Alembic upgrade runs without errors

Alembic downgrade fully reverts schema

No existing tables or code paths are modified

No runtime behavior changes occur

Explicit Instruction

⚠️ STOP after completing schema + migration.

Do NOT:

Implement detection logic

Implement attribution logic

Wire pipelines

Add selectors

Add config flags

This phase is schema-only by design.