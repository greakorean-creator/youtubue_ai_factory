"""
Generation pipeline orchestration.

Execution order:
1. select_inputs() - Select structure, hook type, and topic
2. generate_titles() - Generate title candidates
3. generate_scripts() - Generate scripts for selected titles
4. validate_outputs() - Validate generated content
5. persist_candidates() - Store candidates to database

Each function can be called in isolation.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import select

from src.config import get_settings
from src.database.connection import get_db_session
from src.database.models import CandidateContent
from src.utils.logger import get_logger

logger = get_logger(__name__)


def generate_content_batch(
    category: str,
    count: int = 3,
    dry_run: bool = False,
) -> List[Dict[str, Any]]:
    """
    Generate a batch of content candidates for a category.

    Args:
        category: Category to generate for
        count: Number of candidates to generate
        dry_run: If True, preview without executing

    Returns:
        List of generated candidate dictionaries
    """
    from youtube_ai_factory.core.analysis.client import GPTClient
    from youtube_ai_factory.core.generation import (
        generate_script,
        generate_titles,
        select_generation_inputs,
        validate_script,
        validate_title,
    )

    settings = get_settings()

    print(f"\n{'[DRY RUN] ' if dry_run else ''}Generating {count} candidates for {category}...")

    if dry_run:
        print("Would select inputs, generate titles, and create scripts")
        return []

    client = GPTClient(api_key=settings.openai_api_key, model=settings.openai_model)
    candidates = []
    used_hooks = []
    used_topics = []

    for i in range(count):
        print(f"\n--- Generating candidate {i + 1}/{count} ---")

        # 1. Select inputs (avoiding recently used)
        inputs = select_generation_inputs(
            category=category,
            avoid_hooks=used_hooks[-2:] if len(used_hooks) >= 2 else [],
            avoid_topics=used_topics[-3:] if len(used_topics) >= 3 else [],
        )

        print(f"  Structure: {inputs.structure}")
        print(f"  Hook type: {inputs.hook_type}")
        print(f"  Topic: {inputs.topic}")

        used_hooks.append(inputs.hook_type)
        used_topics.append(inputs.topic)

        # 2. Generate titles
        title_result = generate_titles(
            client=client,
            category=category,
            topic=inputs.topic,
            hook_type=inputs.hook_type,
            structure=inputs.structure,
            count=5,
        )

        if not title_result or not title_result.titles:
            print(f"  Title generation failed, skipping...")
            continue

        # Select best valid title
        selected_title = None
        for title in title_result.titles:
            if validate_title(title, inputs.hook_type):
                selected_title = title
                break

        if not selected_title:
            selected_title = title_result.titles[0]  # Fallback to first

        print(f"  Selected title: {selected_title}")

        # 3. Generate script
        script_result = generate_script(
            client=client,
            category=category,
            title=selected_title,
            topic=inputs.topic,
            hook_type=inputs.hook_type,
            structure=inputs.structure,
        )

        if not script_result:
            print(f"  Script generation failed, skipping...")
            continue

        # 4. Validate script
        validation = validate_script(script_result)

        if not validation["is_valid"]:
            print(f"  Script validation failed: {validation['issues']}")
            # Still store but mark with issues

        # 5. Create candidate
        candidate = {
            "category": category,
            "structure_template": inputs.structure,
            "hook_type": inputs.hook_type,
            "topic": inputs.topic,
            "title": selected_title,
            "script": script_result.full_script,
            "hook_text": script_result.hook_text,
            "section_count": len(script_result.body_sections),
            "has_cta": bool(script_result.cta_text),
            "generation_score": _calculate_generation_score(inputs, validation),
            "status": "draft" if validation["is_valid"] else "needs_review",
            "metadata": {
                "all_titles": title_result.titles,
                "word_count": script_result.total_word_count,
                "duration_seconds": script_result.estimated_duration_seconds,
                "validation": validation,
                "selection_metadata": inputs.metadata,
            },
        }

        candidates.append(candidate)
        print(f"  Generated successfully (score: {candidate['generation_score']:.2f})")

    return candidates


def persist_candidates(
    candidates: List[Dict[str, Any]],
    dry_run: bool = False,
) -> int:
    """
    Persist generated candidates to database.

    Args:
        candidates: List of candidate dictionaries
        dry_run: If True, preview without executing

    Returns:
        Number of candidates persisted
    """
    print(f"\n{'[DRY RUN] ' if dry_run else ''}Persisting {len(candidates)} candidates...")

    if dry_run:
        print("Would store candidates to database")
        return 0

    persisted = 0

    with get_db_session() as session:
        for candidate in candidates:
            content = CandidateContent(
                category=candidate["category"],
                structure_template=candidate.get("structure_template"),
                hook_type=candidate.get("hook_type"),
                topic=candidate.get("topic"),
                title=candidate["title"],
                script=candidate.get("script"),
                hook_text=candidate.get("hook_text"),
                section_count=candidate.get("section_count"),
                has_cta=candidate.get("has_cta"),
                generation_score=candidate.get("generation_score"),
                status=candidate.get("status", "draft"),
                metadata=candidate.get("metadata"),
            )
            session.add(content)
            persisted += 1

    print(f"Persisted {persisted} candidates")
    return persisted


def run_generation_pipeline(
    category: str = None,
    count: int = 3,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Run the full generation pipeline.

    Execution order:
    1. For each category:
       a. Generate content batch
       b. Persist candidates

    Args:
        category: Optional category filter (None = all categories)
        count: Number of candidates per category
        dry_run: If True, preview without executing

    Returns:
        Summary of generation results
    """
    settings = get_settings()
    categories = [category] if category else settings.categories_list

    summary = {
        "total_generated": 0,
        "total_persisted": 0,
        "by_category": {},
    }

    for cat in categories:
        print(f"\n{'=' * 50}")
        print(f"Generating content for: {cat}")
        print("=" * 50)

        # Generate candidates
        candidates = generate_content_batch(
            category=cat,
            count=count,
            dry_run=dry_run,
        )

        # Persist candidates
        persisted = persist_candidates(candidates, dry_run=dry_run)

        summary["total_generated"] += len(candidates)
        summary["total_persisted"] += persisted
        summary["by_category"][cat] = {
            "generated": len(candidates),
            "persisted": persisted,
        }

    return summary


def list_candidates(
    category: str = None,
    status: str = None,
    limit: int = 10,
) -> List[Dict[str, Any]]:
    """
    List generated candidates.

    Args:
        category: Optional category filter
        status: Optional status filter (draft, approved, rejected)
        limit: Maximum candidates to return

    Returns:
        List of candidate dictionaries
    """
    with get_db_session() as session:
        query = select(CandidateContent).order_by(
            CandidateContent.created_at.desc()
        )

        if category:
            query = query.where(CandidateContent.category == category)

        if status:
            query = query.where(CandidateContent.status == status)

        query = query.limit(limit)

        results = session.execute(query).scalars().all()

        return [
            {
                "id": r.id,
                "category": r.category,
                "title": r.title,
                "hook_type": r.hook_type,
                "topic": r.topic,
                "status": r.status,
                "generation_score": r.generation_score,
                "created_at": r.created_at.isoformat(),
            }
            for r in results
        ]


def approve_candidate(candidate_id: int) -> bool:
    """
    Approve a candidate for publishing.

    Args:
        candidate_id: ID of candidate to approve

    Returns:
        True if approved, False if not found
    """
    with get_db_session() as session:
        candidate = session.get(CandidateContent, candidate_id)
        if candidate:
            candidate.status = "approved"
            return True
        return False


def reject_candidate(candidate_id: int, reason: str) -> bool:
    """
    Reject a candidate.

    Args:
        candidate_id: ID of candidate to reject
        reason: Rejection reason

    Returns:
        True if rejected, False if not found
    """
    with get_db_session() as session:
        candidate = session.get(CandidateContent, candidate_id)
        if candidate:
            candidate.status = "rejected"
            candidate.rejection_reason = reason
            return True
        return False


# --- Helper Functions ---


def _calculate_generation_score(inputs, validation: Dict[str, Any]) -> float:
    """
    Calculate a pre-publish generation score.

    Args:
        inputs: SelectionResult with metadata
        validation: Script validation results

    Returns:
        Score between 0 and 100
    """
    score = 50.0  # Base score

    # Add points for input quality
    metadata = inputs.metadata
    score += metadata.get("structure_weight", 0) * 10
    score += metadata.get("hook_weight", 0) * 10
    score += metadata.get("topic_score", 0) * 10

    # Penalize validation issues
    if not validation["is_valid"]:
        score -= len(validation.get("issues", [])) * 5

    # Bonus for optimal duration
    duration = validation.get("duration", 0)
    if 45 <= duration <= 55:
        score += 10
    elif 40 <= duration <= 60:
        score += 5

    return min(100.0, max(0.0, score))
