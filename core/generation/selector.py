"""
Selection logic for generation inputs.
Selects structure, hook type, and topic based on analysis data.

Phase 6 Enhancement:
- Integrates performance-based weights from attribution engine
- Blends viral score data with real upload performance data
- Uses confidence-weighted selection for proven patterns

Phase 7 Enhancement:
- Integrates autonomous selector with penalty-aware weighting
- Combines Phase 6 positive signals with Phase 4.5 negative signals
- Applies mandatory guardrails for stable, fair selection
- Full explainability for every selection decision
"""

import random
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, select


# Weight blending between viral score data and performance attribution data
# Higher values favor performance-based selection (Phase 6 feedback)
PERFORMANCE_WEIGHT_BLEND = 0.5  # 50% viral data, 50% performance data


def get_penalty_score(
    category: str,
    entity_type: str,
    entity_key: str,
) -> Tuple[float, float, int]:
    """
    Get penalty score for an entity from Phase 4.5 failure feedback.

    Args:
        category: Content category
        entity_type: "structure", "hook", or "title"
        entity_key: The template/type/pattern identifier

    Returns:
        Tuple of (penalty_score, confidence, sample_count)
    """
    from src.database.connection import get_db_session
    from src.database.models import PenaltyScore

    with get_db_session() as session:
        result = session.execute(
            select(PenaltyScore).where(
                PenaltyScore.category == category,
                PenaltyScore.entity_type == entity_type,
                PenaltyScore.entity_key == entity_key,
            )
        ).scalar_one_or_none()

        if result:
            return result.penalty_score, result.confidence, result.sample_count

    return 0.0, 0.0, 0  # No penalty if no data


@dataclass
class SelectionResult:
    """Result of asset selection."""

    structure: str
    hook_type: str
    topic: str
    metadata: Dict[str, Any]


def get_performance_score(
    category: str,
    entity_type: str,
    entity_key: str,
) -> Tuple[float, float]:
    """
    Get performance-based score for an entity from Phase 6 attribution.

    Args:
        category: Content category
        entity_type: "structure", "hook", or "title"
        entity_key: The template/type/pattern identifier

    Returns:
        Tuple of (score, confidence) where score is 0-100 and confidence is 0-1
    """
    from src.database.connection import get_db_session
    from src.database.models import StructureScore, HookScore, TitlePatternScore

    with get_db_session() as session:
        if entity_type == "structure":
            result = session.execute(
                select(StructureScore).where(
                    StructureScore.category == category,
                    StructureScore.structure_template == entity_key,
                )
            ).scalar_one_or_none()
        elif entity_type == "hook":
            result = session.execute(
                select(HookScore).where(
                    HookScore.category == category,
                    HookScore.hook_type == entity_key,
                )
            ).scalar_one_or_none()
        elif entity_type == "title":
            result = session.execute(
                select(TitlePatternScore).where(
                    TitlePatternScore.category == category,
                    TitlePatternScore.pattern_signature == entity_key,
                )
            ).scalar_one_or_none()
        else:
            return 50.0, 0.0  # Neutral if unknown type

        if result:
            return result.score, result.confidence

    return 50.0, 0.0  # Neutral if no data


def blend_weights(
    viral_weight: float,
    performance_score: float,
    performance_confidence: float,
    blend_ratio: float = PERFORMANCE_WEIGHT_BLEND,
) -> float:
    """
    Blend viral-based weight with performance-based score.

    Uses confidence to determine how much to trust performance data.
    Low confidence = rely more on viral data
    High confidence = rely more on performance data

    Args:
        viral_weight: Weight from viral score analysis
        performance_score: Score from performance attribution (0-100)
        performance_confidence: Confidence in performance score (0-1)
        blend_ratio: Base blend ratio

    Returns:
        Blended weight for selection
    """
    # Normalize performance score to similar scale as viral weights
    performance_weight = performance_score / 100

    # Adjust blend ratio by confidence
    # Low confidence = less performance weight
    effective_blend = blend_ratio * performance_confidence

    # Blend the weights
    blended = (
        viral_weight * (1 - effective_blend) +
        performance_weight * effective_blend
    )

    return blended


def select_structure(
    category: str,
    recent_days: int = 7,
    db_session=None,
    use_performance_weights: bool = True,
) -> Tuple[str, float]:
    """
    Select a structure template based on historical performance.

    Phase 6 Enhancement: Blends viral score data with performance attribution
    data for proven pattern selection.

    Args:
        category: Category to select for
        recent_days: Days to look back
        db_session: Optional database session
        use_performance_weights: Whether to blend in Phase 6 performance data

    Returns:
        Tuple of (structure_template, selection_weight)
    """
    from src.database.connection import get_db_session
    from src.database.models import ScriptAnalysis, TrendingCandidate, Video

    structures = []
    viral_weights = []

    with get_db_session() as session:
        cutoff = datetime.utcnow() - timedelta(days=recent_days)

        # Get structures with their associated viral scores
        results = session.execute(
            select(
                ScriptAnalysis.overall_structure,
                func.avg(TrendingCandidate.viral_score).label("avg_score"),
                func.count(ScriptAnalysis.id).label("count"),
            )
            .join(Video, ScriptAnalysis.video_id == Video.video_id)
            .join(TrendingCandidate, Video.video_id == TrendingCandidate.video_id)
            .where(
                Video.category == category,
                ScriptAnalysis.created_at >= cutoff,
                ScriptAnalysis.overall_structure.isnot(None),
            )
            .group_by(ScriptAnalysis.overall_structure)
            .order_by(func.avg(TrendingCandidate.viral_score).desc())
        ).all()

        for structure, avg_score, count in results:
            if structure:
                structures.append(structure)
                # Weight by score and frequency
                viral_weight = (avg_score or 50) * (1 + count * 0.1)
                viral_weights.append(viral_weight)

    if not structures:
        # Default structure if no data
        return "hook → content → payoff → CTA", 1.0

    # Blend with performance weights if enabled (Phase 6)
    if use_performance_weights:
        weights = []
        for structure, viral_weight in zip(structures, viral_weights):
            perf_score, confidence = get_performance_score(
                category, "structure", structure
            )
            blended = blend_weights(
                viral_weight / max(viral_weights),  # Normalize to 0-1
                perf_score,
                confidence,
            )
            weights.append(blended)
    else:
        weights = viral_weights

    # Probabilistic selection weighted by performance
    total_weight = sum(weights)
    normalized_weights = [w / total_weight for w in weights]

    selected_idx = random.choices(range(len(structures)), weights=normalized_weights)[0]
    return structures[selected_idx], normalized_weights[selected_idx]


def select_hook_type(
    category: str,
    recent_days: int = 7,
    avoid_types: List[str] = None,
    use_performance_weights: bool = True,
) -> Tuple[str, float]:
    """
    Select a hook type based on performance and variety.

    Phase 6 Enhancement: Blends viral score data with performance attribution
    data for proven hook selection.

    Args:
        category: Category to select for
        recent_days: Days to look back
        avoid_types: Hook types to avoid (for variety)
        use_performance_weights: Whether to blend in Phase 6 performance data

    Returns:
        Tuple of (hook_type, selection_weight)
    """
    from src.config import HOOK_TYPES
    from src.database.connection import get_db_session
    from src.database.models import ScriptAnalysis, TrendingCandidate, Video

    avoid_types = avoid_types or []
    hook_viral_scores = {}

    with get_db_session() as session:
        cutoff = datetime.utcnow() - timedelta(days=recent_days)

        # Get hook types with their associated viral scores
        results = session.execute(
            select(
                ScriptAnalysis.hook_type,
                func.avg(TrendingCandidate.viral_score).label("avg_score"),
                func.count(ScriptAnalysis.id).label("count"),
            )
            .join(Video, ScriptAnalysis.video_id == Video.video_id)
            .join(TrendingCandidate, Video.video_id == TrendingCandidate.video_id)
            .where(
                Video.category == category,
                ScriptAnalysis.created_at >= cutoff,
                ScriptAnalysis.hook_type.isnot(None),
            )
            .group_by(ScriptAnalysis.hook_type)
        ).all()

        for hook_type, avg_score, count in results:
            if hook_type and hook_type not in avoid_types:
                # Penalize overused hooks
                overuse_penalty = max(0.5, 1.0 - (count * 0.05))
                hook_viral_scores[hook_type] = {
                    "viral_weight": (avg_score or 50) * overuse_penalty,
                    "count": count,
                }

    if not hook_viral_scores:
        # Default to random hook type if no data
        available = [h for h in HOOK_TYPES if h not in avoid_types]
        if not available:
            available = HOOK_TYPES
        return random.choice(available), 1.0

    # Blend with performance weights if enabled (Phase 6)
    hooks = list(hook_viral_scores.keys())
    weights = []
    max_viral = max(h["viral_weight"] for h in hook_viral_scores.values())

    for hook_type in hooks:
        viral_weight = hook_viral_scores[hook_type]["viral_weight"]

        if use_performance_weights:
            perf_score, confidence = get_performance_score(
                category, "hook", hook_type
            )
            blended = blend_weights(
                viral_weight / max_viral,  # Normalize to 0-1
                perf_score,
                confidence,
            )
            weights.append(blended)
        else:
            weights.append(viral_weight)

    # Probabilistic selection
    total_weight = sum(weights)
    normalized_weights = [w / total_weight for w in weights]

    selected_idx = random.choices(range(len(hooks)), weights=normalized_weights)[0]
    return hooks[selected_idx], normalized_weights[selected_idx]


def select_topic(
    category: str,
    recent_days: int = 3,
    avoid_topics: List[str] = None,
) -> Tuple[str, float]:
    """
    Select a trending topic for the category.

    Args:
        category: Category to select for
        recent_days: Days to look back for trends
        avoid_topics: Topics to avoid (for variety)

    Returns:
        Tuple of (topic, trend_score)
    """
    from src.database.connection import get_db_session
    from src.database.models import TrendingCandidate, Video

    avoid_topics = avoid_topics or []
    topic_scores = {}

    with get_db_session() as session:
        cutoff = datetime.utcnow() - timedelta(days=recent_days)

        # Get high-scoring videos and extract topics from titles
        results = session.execute(
            select(Video.title, TrendingCandidate.viral_score)
            .join(TrendingCandidate, Video.video_id == TrendingCandidate.video_id)
            .where(
                Video.category == category,
                TrendingCandidate.evaluated_at >= cutoff,
                TrendingCandidate.viral_score >= 50,  # Only consider decent performers
            )
            .order_by(TrendingCandidate.viral_score.desc())
            .limit(50)
        ).all()

        # Extract topic keywords from titles
        for title, score in results:
            if title:
                # Simple topic extraction - take key phrases
                words = title.lower().split()
                # Filter common words and create topic phrases
                topic_words = [w for w in words if len(w) > 3]
                if topic_words:
                    topic = " ".join(topic_words[:3])
                    if topic not in avoid_topics:
                        if topic in topic_scores:
                            topic_scores[topic] += score
                        else:
                            topic_scores[topic] = score

    if not topic_scores:
        # Default topics by category
        default_topics = {
            "cooking": "quick easy recipe",
            "fitness": "home workout tips",
            "fortune": "today's luck forecast",
        }
        return default_topics.get(category, "trending tips"), 1.0

    # Select by trend score with freshness decay
    topics = list(topic_scores.keys())
    scores = list(topic_scores.values())
    total_score = sum(scores)
    normalized_scores = [s / total_score for s in scores]

    selected_idx = random.choices(range(len(topics)), weights=normalized_scores)[0]
    return topics[selected_idx], normalized_scores[selected_idx]


def select_generation_inputs(
    category: str,
    avoid_hooks: List[str] = None,
    avoid_topics: List[str] = None,
    use_performance_weights: bool = True,
    use_autonomous_selector: bool = False,
) -> SelectionResult:
    """
    Select all inputs for content generation.

    Phase 6 Enhancement: Can optionally use performance-based weights from
    the attribution engine for proven pattern selection.

    Phase 7 Enhancement: Can optionally use autonomous selector with
    penalty-aware weighting for fully automated selection.

    Args:
        category: Category to generate for
        avoid_hooks: Hook types to avoid
        avoid_topics: Topics to avoid
        use_performance_weights: Whether to use Phase 6 performance data
        use_autonomous_selector: Whether to use Phase 7 autonomous selection

    Returns:
        SelectionResult with structure, hook_type, topic
    """
    # Phase 7: Use autonomous selector if enabled
    if use_autonomous_selector:
        return _select_with_autonomous_selector(
            category=category,
            avoid_hooks=avoid_hooks,
            avoid_topics=avoid_topics,
        )

    # Traditional selection with optional performance weights
    structure, structure_weight = select_structure(
        category, use_performance_weights=use_performance_weights
    )
    hook_type, hook_weight = select_hook_type(
        category, avoid_types=avoid_hooks, use_performance_weights=use_performance_weights
    )
    topic, topic_score = select_topic(category, avoid_topics=avoid_topics)

    return SelectionResult(
        structure=structure,
        hook_type=hook_type,
        topic=topic,
        metadata={
            "structure_weight": structure_weight,
            "hook_weight": hook_weight,
            "topic_score": topic_score,
            "category": category,
            "performance_weights_enabled": use_performance_weights,
            "autonomous_selector_enabled": False,
        },
    )


def _select_with_autonomous_selector(
    category: str,
    avoid_hooks: List[str] = None,
    avoid_topics: List[str] = None,
) -> SelectionResult:
    """
    Select inputs using the Phase 7 autonomous selector.

    Combines viral scores, performance scores (Phase 6), and penalty scores
    (Phase 4.5) with mandatory guardrails for stable selection.

    Args:
        category: Category to generate for
        avoid_hooks: Hook types to avoid
        avoid_topics: Topics to avoid

    Returns:
        SelectionResult with full autonomous selection metadata
    """
    from youtube_ai_factory.core.selector import (
        AutonomousSelector,
        SelectionCandidate,
        format_decision_report,
    )
    from src.database.connection import get_db_session
    from src.database.models import (
        ScriptAnalysis, TrendingCandidate, Video,
        AutonomousSelectorConfig, SelectionDecision,
    )

    avoid_hooks = avoid_hooks or []
    avoid_topics = avoid_topics or []

    # Load selector configuration from database
    with get_db_session() as session:
        config_record = session.execute(
            select(AutonomousSelectorConfig).where(
                AutonomousSelectorConfig.category == category,
                AutonomousSelectorConfig.is_active == True,
            )
        ).scalar_one_or_none()

    # Initialize autonomous selector
    selector = AutonomousSelector()
    if config_record:
        selector.config = selector.config.from_db_config(config_record)

    # Build structure candidates
    structure_candidates = _build_structure_candidates(category)

    # Build hook candidates
    hook_candidates = _build_hook_candidates(category, avoid_hooks)

    # Select structure using autonomous selector
    if structure_candidates:
        structure_result = selector.select(
            structure_candidates, category, "structure"
        )
        selected_structure = structure_result.selected.entity_key
        structure_metadata = {
            "final_weight": structure_result.selected.final_weight,
            "viral_score": structure_result.selected.viral_score,
            "performance_score": structure_result.selected.performance_score,
            "penalty_score": structure_result.selected.penalty_score,
            "guardrails_applied": structure_result.guardrails_applied,
            "session_id": structure_result.session_id,
            "execution_mode": structure_result.execution_mode,
        }
        structure_explanations = structure_result.explanations
    else:
        selected_structure = "hook → content → payoff → CTA"
        structure_metadata = {"fallback": True}
        structure_explanations = []

    # Select hook using autonomous selector
    if hook_candidates:
        hook_result = selector.select(
            hook_candidates, category, "hook"
        )
        selected_hook = hook_result.selected.entity_key
        hook_metadata = {
            "final_weight": hook_result.selected.final_weight,
            "viral_score": hook_result.selected.viral_score,
            "performance_score": hook_result.selected.performance_score,
            "penalty_score": hook_result.selected.penalty_score,
            "guardrails_applied": hook_result.guardrails_applied,
            "session_id": hook_result.session_id,
            "execution_mode": hook_result.execution_mode,
        }
        hook_explanations = hook_result.explanations
    else:
        from src.config import HOOK_TYPES
        available = [h for h in HOOK_TYPES if h not in avoid_hooks]
        selected_hook = random.choice(available) if available else HOOK_TYPES[0]
        hook_metadata = {"fallback": True}
        hook_explanations = []

    # Topic selection (not yet integrated with autonomous selector)
    topic, topic_score = select_topic(category, avoid_topics=avoid_topics)

    # Log selection decisions if not in shadow mode
    if not selector.is_shadow_mode():
        _log_selection_decision(
            category=category,
            structure=selected_structure,
            structure_metadata=structure_metadata,
            hook=selected_hook,
            hook_metadata=hook_metadata,
            topic=topic,
        )

    return SelectionResult(
        structure=selected_structure,
        hook_type=selected_hook,
        topic=topic,
        metadata={
            "category": category,
            "autonomous_selector_enabled": True,
            "execution_mode": selector.config.shadow_mode and "shadow" or "autonomous",
            "structure": structure_metadata,
            "hook": hook_metadata,
            "topic_score": topic_score,
            "structure_explanations": [e.to_dict() for e in structure_explanations],
            "hook_explanations": [e.to_dict() for e in hook_explanations],
        },
    )


def _build_structure_candidates(category: str) -> List["SelectionCandidate"]:
    """Build selection candidates for structure templates."""
    from youtube_ai_factory.core.selector import SelectionCandidate
    from src.database.connection import get_db_session
    from src.database.models import ScriptAnalysis, TrendingCandidate, Video

    candidates = []
    recent_days = 14

    with get_db_session() as session:
        cutoff = datetime.utcnow() - timedelta(days=recent_days)

        # Get structures with their viral scores
        results = session.execute(
            select(
                ScriptAnalysis.overall_structure,
                func.avg(TrendingCandidate.viral_score).label("avg_score"),
                func.count(ScriptAnalysis.id).label("count"),
            )
            .join(Video, ScriptAnalysis.video_id == Video.video_id)
            .join(TrendingCandidate, Video.video_id == TrendingCandidate.video_id)
            .where(
                Video.category == category,
                ScriptAnalysis.created_at >= cutoff,
                ScriptAnalysis.overall_structure.isnot(None),
            )
            .group_by(ScriptAnalysis.overall_structure)
        ).all()

        for structure, avg_viral, count in results:
            if not structure:
                continue

            # Get performance score (Phase 6)
            perf_score, perf_confidence = get_performance_score(
                category, "structure", structure
            )

            # Get penalty score (Phase 4.5)
            penalty_score, penalty_confidence, penalty_samples = get_penalty_score(
                category, "structure", structure
            )

            # Normalize viral score to 0-1
            viral_normalized = (avg_viral or 50) / 100

            candidate = SelectionCandidate(
                entity_type="structure",
                entity_key=structure,
                category=category,
                viral_score=viral_normalized,
                performance_score=perf_score / 100,  # Normalize to 0-1
                performance_confidence=perf_confidence,
                penalty_score=penalty_score,
                penalty_confidence=penalty_confidence,
                performance_samples=count,
                penalty_samples=penalty_samples,
            )
            candidates.append(candidate)

    return candidates


def _build_hook_candidates(
    category: str,
    avoid_types: List[str] = None,
) -> List["SelectionCandidate"]:
    """Build selection candidates for hook types."""
    from youtube_ai_factory.core.selector import SelectionCandidate
    from src.database.connection import get_db_session
    from src.database.models import ScriptAnalysis, TrendingCandidate, Video

    avoid_types = avoid_types or []
    candidates = []
    recent_days = 14

    with get_db_session() as session:
        cutoff = datetime.utcnow() - timedelta(days=recent_days)

        # Get hooks with their viral scores
        results = session.execute(
            select(
                ScriptAnalysis.hook_type,
                func.avg(TrendingCandidate.viral_score).label("avg_score"),
                func.count(ScriptAnalysis.id).label("count"),
            )
            .join(Video, ScriptAnalysis.video_id == Video.video_id)
            .join(TrendingCandidate, Video.video_id == TrendingCandidate.video_id)
            .where(
                Video.category == category,
                ScriptAnalysis.created_at >= cutoff,
                ScriptAnalysis.hook_type.isnot(None),
            )
            .group_by(ScriptAnalysis.hook_type)
        ).all()

        for hook_type, avg_viral, count in results:
            if not hook_type or hook_type in avoid_types:
                continue

            # Get performance score (Phase 6)
            perf_score, perf_confidence = get_performance_score(
                category, "hook", hook_type
            )

            # Get penalty score (Phase 4.5)
            penalty_score, penalty_confidence, penalty_samples = get_penalty_score(
                category, "hook", hook_type
            )

            # Normalize viral score to 0-1
            viral_normalized = (avg_viral or 50) / 100

            candidate = SelectionCandidate(
                entity_type="hook",
                entity_key=hook_type,
                category=category,
                viral_score=viral_normalized,
                performance_score=perf_score / 100,  # Normalize to 0-1
                performance_confidence=perf_confidence,
                penalty_score=penalty_score,
                penalty_confidence=penalty_confidence,
                performance_samples=count,
                penalty_samples=penalty_samples,
            )
            candidates.append(candidate)

    return candidates


def _log_selection_decision(
    category: str,
    structure: str,
    structure_metadata: Dict[str, Any],
    hook: str,
    hook_metadata: Dict[str, Any],
    topic: str,
) -> None:
    """Log autonomous selection decisions to database."""
    from src.database.connection import get_db_session
    from src.database.models import SelectionDecision
    import json

    with get_db_session() as session:
        # Log structure decision
        if not structure_metadata.get("fallback"):
            structure_decision = SelectionDecision(
                category=category,
                entity_type="structure",
                entity_key=structure,
                viral_score=structure_metadata.get("viral_score"),
                performance_score=structure_metadata.get("performance_score"),
                performance_confidence=None,  # Not tracked separately
                penalty_score=structure_metadata.get("penalty_score"),
                penalty_confidence=None,  # Not tracked separately
                final_weight=structure_metadata.get("final_weight"),
                was_selected=True,
                execution_mode=structure_metadata.get("execution_mode", "autonomous"),
                session_id=structure_metadata.get("session_id"),
                guardrails_triggered=structure_metadata.get("guardrails_applied", []),
            )
            session.add(structure_decision)

        # Log hook decision
        if not hook_metadata.get("fallback"):
            hook_decision = SelectionDecision(
                category=category,
                entity_type="hook",
                entity_key=hook,
                viral_score=hook_metadata.get("viral_score"),
                performance_score=hook_metadata.get("performance_score"),
                performance_confidence=None,
                penalty_score=hook_metadata.get("penalty_score"),
                penalty_confidence=None,
                final_weight=hook_metadata.get("final_weight"),
                was_selected=True,
                execution_mode=hook_metadata.get("execution_mode", "autonomous"),
                session_id=hook_metadata.get("session_id"),
                guardrails_triggered=hook_metadata.get("guardrails_applied", []),
            )
            session.add(hook_decision)

        session.commit()


def check_autonomous_selector_status(category: str) -> Dict[str, Any]:
    """
    Check the status of autonomous selector for a category.

    Returns configuration and recent selection statistics.
    """
    from src.database.connection import get_db_session
    from src.database.models import AutonomousSelectorConfig, SelectionDecision
    from sqlalchemy import func

    with get_db_session() as session:
        # Get config
        config = session.execute(
            select(AutonomousSelectorConfig).where(
                AutonomousSelectorConfig.category == category,
            )
        ).scalar_one_or_none()

        # Get recent selection stats
        recent_cutoff = datetime.utcnow() - timedelta(days=7)
        stats = session.execute(
            select(
                SelectionDecision.entity_type,
                SelectionDecision.execution_mode,
                func.count(SelectionDecision.id).label("count"),
            )
            .where(
                SelectionDecision.category == category,
                SelectionDecision.created_at >= recent_cutoff,
            )
            .group_by(SelectionDecision.entity_type, SelectionDecision.execution_mode)
        ).all()

    return {
        "category": category,
        "config": {
            "enabled": config.enable_autonomous_selector if config else False,
            "shadow_mode": config.shadow_mode if config else True,
            "penalty_blend_ratio": config.penalty_blend_ratio if config else 0.5,
            "exploration_rate": config.exploration_rate if config else 0.1,
        } if config else {"enabled": False, "shadow_mode": True},
        "recent_selections": [
            {
                "entity_type": entity_type,
                "execution_mode": mode,
                "count": count,
            }
            for entity_type, mode, count in stats
        ],
    }
