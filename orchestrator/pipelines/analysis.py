"""
Analysis pipeline orchestration.

Execution order:
1. select_candidates() - Select top N videos by viral score
2. ensure_transcripts() - Run Whisper transcription if needed
3. run_hook_analysis() - Classify hooks for each video
4. run_structure_analysis() - Extract script structure
5. aggregate_patterns() - Aggregate patterns per category/day
6. persist_results() - Store all results to DB

Each function can be called in isolation.
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select

from src.config import HOOK_TYPES, get_settings
from src.database.connection import get_db_session
from src.database.models import (
    AnalysisStatus,
    PatternResult,
    ScriptAnalysis,
    Transcript,
    TrendingCandidate,
    Video,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)


def select_candidates(
    category: str = None,
    dry_run: bool = False,
) -> List[Tuple[str, str, float]]:
    """
    Select top N videos by viral score for analysis.

    Args:
        category: Optional category filter
        dry_run: If True, preview without executing

    Returns:
        List of (video_id, title, viral_score) tuples
    """
    settings = get_settings()

    print(f"\n{'[DRY RUN] ' if dry_run else ''}Selecting candidates for analysis...")

    if dry_run:
        print(
            f"Would select top {settings.analysis_top_n} videos "
            f"with score >= {settings.viral_score_threshold}"
        )
        return []

    candidates = []

    with get_db_session() as session:
        query = (
            select(Video, TrendingCandidate)
            .join(TrendingCandidate, Video.video_id == TrendingCandidate.video_id)
            .where(TrendingCandidate.viral_score >= settings.viral_score_threshold)
        )

        if category:
            query = query.where(Video.category == category)

        query = query.order_by(TrendingCandidate.viral_score.desc()).limit(
            settings.analysis_top_n
        )

        results = session.execute(query).all()

        for video, candidate in results:
            candidates.append((video.video_id, video.title, candidate.viral_score))

    print(f"Selected {len(candidates)} candidates for analysis")
    return candidates


def ensure_transcripts(
    video_ids: List[str],
    dry_run: bool = False,
) -> Dict[str, str]:
    """
    Ensure transcripts exist for all videos.

    Args:
        video_ids: List of video IDs to transcribe
        dry_run: If True, preview without executing

    Returns:
        Dict mapping video_id to transcript_text
    """
    from src.analyzers.whisper_transcriber import WhisperTranscriber

    settings = get_settings()

    print(f"\n{'[DRY RUN] ' if dry_run else ''}Ensuring transcripts...")

    if dry_run:
        print(f"Would transcribe {len(video_ids)} videos if needed")
        return {}

    transcriber = WhisperTranscriber()
    transcripts = {}

    for video_id in video_ids:
        # Get or create analysis status
        status = _get_or_create_analysis_status(video_id)

        # Skip if already completed
        if status.whisper_status == "completed":
            existing = transcriber.get_existing_transcript(video_id)
            if existing:
                transcripts[video_id] = existing.transcript_text
                print(f"  {video_id}: Using existing transcript")
                continue

        # Skip if max retries exceeded
        if status.whisper_attempts >= settings.whisper_max_retries:
            print(f"  {video_id}: Max retries exceeded, skipping")
            continue

        # Attempt transcription
        _update_analysis_status(video_id, whisper_status="in_progress")
        _increment_whisper_attempts(video_id)

        try:
            result = transcriber.transcribe_video(video_id)

            if result:
                transcriber.store_transcript(result)
                transcripts[video_id] = result.transcript_text
                _update_analysis_status(video_id, whisper_status="completed")
                print(f"  {video_id}: Transcription complete")
            else:
                _update_analysis_status(
                    video_id,
                    whisper_status="failed",
                    whisper_error="Transcription returned None",
                )
                print(f"  {video_id}: Transcription failed")

        except Exception as e:
            _update_analysis_status(
                video_id, whisper_status="failed", whisper_error=str(e)
            )
            print(f"  {video_id}: Error - {e}")

    print(f"Transcripts ready: {len(transcripts)}/{len(video_ids)}")
    return transcripts


def run_hook_analysis(
    video_transcripts: Dict[str, str],
    dry_run: bool = False,
) -> Dict[str, Dict[str, Any]]:
    """
    Run hook classification for each video.

    Args:
        video_transcripts: Dict mapping video_id to transcript_text
        dry_run: If True, preview without executing

    Returns:
        Dict mapping video_id to hook analysis results
    """
    from youtube_ai_factory.core.analysis import GPTClient, analyze_hook

    settings = get_settings()

    print(f"\n{'[DRY RUN] ' if dry_run else ''}Running hook analysis...")

    if dry_run:
        print(f"Would analyze hooks for {len(video_transcripts)} videos")
        return {}

    client = GPTClient(api_key=settings.openai_api_key, model=settings.openai_model)
    results = {}

    for video_id, transcript in video_transcripts.items():
        status = _get_or_create_analysis_status(video_id)

        # Skip if already completed
        if status.hook_status == "completed":
            print(f"  {video_id}: Hook analysis already complete")
            continue

        # Skip if max retries exceeded
        if status.hook_attempts >= settings.gpt_max_retries:
            print(f"  {video_id}: Max retries exceeded, skipping")
            continue

        # Get video title
        title = _get_video_title(video_id)

        # Extract hook (first ~20 words)
        words = transcript.split()
        hook_transcript = " ".join(words[:20]) if len(words) > 20 else transcript

        _update_analysis_status(video_id, hook_status="in_progress")
        _increment_hook_attempts(video_id)

        try:
            result = analyze_hook(
                client=client,
                title=title,
                hook_transcript=hook_transcript,
                hook_types=HOOK_TYPES,
            )

            if result:
                results[video_id] = {
                    "hook_text": result.hook_text,
                    "hook_type": result.hook_type,
                    "confidence": result.confidence,
                }
                _update_analysis_status(video_id, hook_status="completed")
                print(f"  {video_id}: {result.hook_type} ({result.confidence:.2f})")
            else:
                _update_analysis_status(
                    video_id, hook_status="failed", hook_error="Analysis returned None"
                )
                print(f"  {video_id}: Hook analysis failed")

        except Exception as e:
            _update_analysis_status(video_id, hook_status="failed", hook_error=str(e))
            print(f"  {video_id}: Error - {e}")

    print(f"Hook analysis complete: {len(results)}/{len(video_transcripts)}")
    return results


def run_structure_analysis(
    video_transcripts: Dict[str, str],
    dry_run: bool = False,
) -> Dict[str, Dict[str, Any]]:
    """
    Run structure analysis for each video.

    Args:
        video_transcripts: Dict mapping video_id to transcript_text
        dry_run: If True, preview without executing

    Returns:
        Dict mapping video_id to structure analysis results
    """
    from youtube_ai_factory.core.analysis import GPTClient, analyze_structure

    settings = get_settings()

    print(f"\n{'[DRY RUN] ' if dry_run else ''}Running structure analysis...")

    if dry_run:
        print(f"Would analyze structure for {len(video_transcripts)} videos")
        return {}

    client = GPTClient(api_key=settings.openai_api_key, model=settings.openai_model)
    results = {}

    for video_id, transcript in video_transcripts.items():
        status = _get_or_create_analysis_status(video_id)

        # Skip if already completed
        if status.structure_status == "completed":
            print(f"  {video_id}: Structure analysis already complete")
            continue

        # Skip if max retries exceeded
        if status.structure_attempts >= settings.gpt_max_retries:
            print(f"  {video_id}: Max retries exceeded, skipping")
            continue

        _update_analysis_status(video_id, structure_status="in_progress")
        _increment_structure_attempts(video_id)

        try:
            result = analyze_structure(client=client, full_transcript=transcript)

            if result:
                results[video_id] = {
                    "overall_structure": result.overall_structure,
                    "total_sentences": result.total_sentences,
                    "avg_sentence_length_seconds": result.avg_sentence_length_seconds,
                    "presence_of_cta": result.presence_of_cta,
                }
                _update_analysis_status(video_id, structure_status="completed")
                print(f"  {video_id}: {result.overall_structure}")
            else:
                _update_analysis_status(
                    video_id,
                    structure_status="failed",
                    structure_error="Analysis returned None",
                )
                print(f"  {video_id}: Structure analysis failed")

        except Exception as e:
            _update_analysis_status(
                video_id, structure_status="failed", structure_error=str(e)
            )
            print(f"  {video_id}: Error - {e}")

    print(f"Structure analysis complete: {len(results)}/{len(video_transcripts)}")
    return results


def aggregate_category_patterns(
    category: str,
    analysis_date: date = None,
    dry_run: bool = False,
) -> Optional[Dict[str, Any]]:
    """
    Aggregate patterns for a category.

    Args:
        category: Category to aggregate
        analysis_date: Date to aggregate for (default: today)
        dry_run: If True, preview without executing

    Returns:
        Pattern aggregation results or None
    """
    from youtube_ai_factory.core.analysis import GPTClient, aggregate_patterns

    settings = get_settings()
    analysis_date = analysis_date or date.today()

    print(
        f"\n{'[DRY RUN] ' if dry_run else ''}Aggregating patterns for {category}..."
    )

    if dry_run:
        print("Would aggregate patterns from recent analyses")
        return None

    # Gather recent analyses for this category
    video_analyses = _get_recent_analyses(category)

    if not video_analyses:
        print(f"  No analyses found for {category}")
        return None

    client = GPTClient(api_key=settings.openai_api_key, model=settings.openai_model)

    try:
        result = aggregate_patterns(client=client, video_analyses=video_analyses)

        if result:
            pattern_data = {
                "top_hook_types": result.top_hook_types,
                "avg_cut_interval_seconds": result.avg_cut_interval_seconds,
                "subtitle_usage": result.subtitle_usage,
                "first_frame_text_frequency": result.first_frame_text_frequency,
            }

            # Store pattern result
            _store_pattern_result(category, analysis_date, pattern_data, len(video_analyses))

            print(f"  Top hooks: {', '.join(result.top_hook_types)}")
            return pattern_data
        else:
            print(f"  Pattern aggregation failed")
            return None

    except Exception as e:
        print(f"  Error: {e}")
        return None


def persist_analysis_results(
    hook_results: Dict[str, Dict[str, Any]],
    structure_results: Dict[str, Dict[str, Any]],
    transcripts: Dict[str, str],
    dry_run: bool = False,
) -> int:
    """
    Persist all analysis results to database.

    Args:
        hook_results: Hook analysis results by video_id
        structure_results: Structure analysis results by video_id
        transcripts: Transcripts by video_id
        dry_run: If True, preview without executing

    Returns:
        Number of records updated
    """
    print(f"\n{'[DRY RUN] ' if dry_run else ''}Persisting analysis results...")

    if dry_run:
        print(f"Would persist results for {len(transcripts)} videos")
        return 0

    updated_count = 0

    with get_db_session() as session:
        for video_id in transcripts:
            hook = hook_results.get(video_id, {})
            structure = structure_results.get(video_id, {})
            transcript = transcripts.get(video_id)

            # Get or create ScriptAnalysis
            existing = session.execute(
                select(ScriptAnalysis).where(ScriptAnalysis.video_id == video_id)
            ).scalar_one_or_none()

            if existing:
                if hook:
                    existing.hook_text = hook.get("hook_text")
                    existing.hook_type = hook.get("hook_type")
                    existing.hook_confidence = hook.get("confidence")
                if structure:
                    existing.overall_structure = structure.get("overall_structure")
                    existing.total_sentences = structure.get("total_sentences")
                    existing.avg_sentence_length_seconds = structure.get(
                        "avg_sentence_length_seconds"
                    )
                    existing.has_cta = structure.get("presence_of_cta")
                if transcript:
                    existing.full_script = transcript
                updated_count += 1
            else:
                analysis = ScriptAnalysis(
                    video_id=video_id,
                    hook_text=hook.get("hook_text"),
                    hook_type=hook.get("hook_type"),
                    hook_confidence=hook.get("confidence"),
                    full_script=transcript,
                    overall_structure=structure.get("overall_structure"),
                    total_sentences=structure.get("total_sentences"),
                    avg_sentence_length_seconds=structure.get(
                        "avg_sentence_length_seconds"
                    ),
                    has_cta=structure.get("presence_of_cta"),
                )
                session.add(analysis)
                updated_count += 1

            # Update overall status
            _update_overall_status(video_id)

    print(f"Persisted {updated_count} analysis records")
    return updated_count


def run_analysis_pipeline(
    category: str = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Run the full analysis pipeline.

    Execution order:
    1. select_candidates
    2. ensure_transcripts
    3. run_hook_analysis
    4. run_structure_analysis
    5. aggregate_patterns
    6. persist_results

    Args:
        category: Optional category filter
        dry_run: If True, preview without executing

    Returns:
        Summary of pipeline results
    """
    settings = get_settings()
    categories = [category] if category else settings.categories_list

    summary = {
        "candidates_selected": 0,
        "transcripts_created": 0,
        "hooks_analyzed": 0,
        "structures_analyzed": 0,
        "patterns_aggregated": 0,
        "records_persisted": 0,
    }

    for cat in categories:
        print(f"\n{'=' * 50}")
        print(f"Processing category: {cat}")
        print("=" * 50)

        # 1. Select candidates
        candidates = select_candidates(category=cat, dry_run=dry_run)
        summary["candidates_selected"] += len(candidates)

        if not candidates and not dry_run:
            print(f"No candidates for {cat}, skipping...")
            continue

        video_ids = [c[0] for c in candidates]

        # 2. Ensure transcripts
        transcripts = ensure_transcripts(video_ids, dry_run=dry_run)
        summary["transcripts_created"] += len(transcripts)

        if not transcripts and not dry_run:
            print(f"No transcripts for {cat}, skipping analysis...")
            continue

        # 3. Run hook analysis
        hook_results = run_hook_analysis(transcripts, dry_run=dry_run)
        summary["hooks_analyzed"] += len(hook_results)

        # 4. Run structure analysis
        structure_results = run_structure_analysis(transcripts, dry_run=dry_run)
        summary["structures_analyzed"] += len(structure_results)

        # 5. Aggregate patterns
        pattern_result = aggregate_category_patterns(cat, dry_run=dry_run)
        if pattern_result:
            summary["patterns_aggregated"] += 1

        # 6. Persist results
        persisted = persist_analysis_results(
            hook_results, structure_results, transcripts, dry_run=dry_run
        )
        summary["records_persisted"] += persisted

    return summary


# --- Helper Functions ---


def _get_or_create_analysis_status(video_id: str) -> AnalysisStatus:
    """Get or create analysis status for a video."""
    with get_db_session() as session:
        existing = session.execute(
            select(AnalysisStatus).where(AnalysisStatus.video_id == video_id)
        ).scalar_one_or_none()

        if existing:
            return existing

        status = AnalysisStatus(video_id=video_id)
        session.add(status)
        session.flush()
        return status


def _update_analysis_status(video_id: str, **kwargs) -> None:
    """Update analysis status fields."""
    with get_db_session() as session:
        status = session.execute(
            select(AnalysisStatus).where(AnalysisStatus.video_id == video_id)
        ).scalar_one_or_none()

        if status:
            for key, value in kwargs.items():
                if hasattr(status, key):
                    setattr(status, key, value)


def _increment_whisper_attempts(video_id: str) -> None:
    """Increment Whisper attempt counter."""
    with get_db_session() as session:
        status = session.execute(
            select(AnalysisStatus).where(AnalysisStatus.video_id == video_id)
        ).scalar_one_or_none()
        if status:
            status.whisper_attempts += 1


def _increment_hook_attempts(video_id: str) -> None:
    """Increment hook attempt counter."""
    with get_db_session() as session:
        status = session.execute(
            select(AnalysisStatus).where(AnalysisStatus.video_id == video_id)
        ).scalar_one_or_none()
        if status:
            status.hook_attempts += 1


def _increment_structure_attempts(video_id: str) -> None:
    """Increment structure attempt counter."""
    with get_db_session() as session:
        status = session.execute(
            select(AnalysisStatus).where(AnalysisStatus.video_id == video_id)
        ).scalar_one_or_none()
        if status:
            status.structure_attempts += 1


def _update_overall_status(video_id: str) -> None:
    """Update overall analysis status based on component statuses."""
    with get_db_session() as session:
        status = session.execute(
            select(AnalysisStatus).where(AnalysisStatus.video_id == video_id)
        ).scalar_one_or_none()

        if not status:
            return

        # Determine overall status
        statuses = [status.whisper_status, status.hook_status, status.structure_status]

        if all(s == "completed" for s in statuses):
            status.overall_status = "completed"
        elif any(s == "failed" for s in statuses):
            status.overall_status = "failed"
        elif any(s == "in_progress" for s in statuses):
            status.overall_status = "in_progress"
        else:
            status.overall_status = "pending"


def _get_video_title(video_id: str) -> str:
    """Get video title from database."""
    with get_db_session() as session:
        video = session.execute(
            select(Video).where(Video.video_id == video_id)
        ).scalar_one_or_none()
        return video.title if video else ""


def _get_recent_analyses(category: str, days: int = 7) -> List[Dict[str, Any]]:
    """Get recent script analyses for a category."""
    from datetime import timedelta

    cutoff = datetime.utcnow() - timedelta(days=days)

    with get_db_session() as session:
        results = session.execute(
            select(ScriptAnalysis)
            .join(Video, ScriptAnalysis.video_id == Video.video_id)
            .where(Video.category == category, ScriptAnalysis.created_at >= cutoff)
        ).scalars().all()

        return [
            {
                "video_id": r.video_id,
                "hook_type": r.hook_type,
                "hook_text": r.hook_text,
                "overall_structure": r.overall_structure,
                "total_sentences": r.total_sentences,
                "has_cta": r.has_cta,
            }
            for r in results
            if r.hook_type  # Only include completed analyses
        ]


def _store_pattern_result(
    category: str,
    analysis_date: date,
    pattern_data: Dict[str, Any],
    video_count: int,
) -> None:
    """Store pattern aggregation result."""
    with get_db_session() as session:
        existing = session.execute(
            select(PatternResult).where(
                PatternResult.category == category,
                PatternResult.analysis_date == analysis_date,
            )
        ).scalar_one_or_none()

        if existing:
            existing.top_hook_types = pattern_data.get("top_hook_types")
            existing.avg_cut_interval_seconds = pattern_data.get(
                "avg_cut_interval_seconds"
            )
            existing.subtitle_usage = pattern_data.get("subtitle_usage")
            existing.first_frame_text_frequency = pattern_data.get(
                "first_frame_text_frequency"
            )
            existing.analyzed_video_count = video_count
            existing.raw_data = pattern_data
        else:
            result = PatternResult(
                category=category,
                analysis_date=analysis_date,
                top_hook_types=pattern_data.get("top_hook_types"),
                avg_cut_interval_seconds=pattern_data.get("avg_cut_interval_seconds"),
                subtitle_usage=pattern_data.get("subtitle_usage"),
                first_frame_text_frequency=pattern_data.get(
                    "first_frame_text_frequency"
                ),
                analyzed_video_count=video_count,
                raw_data=pattern_data,
            )
            session.add(result)
