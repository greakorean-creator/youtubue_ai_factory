"""
Full Pipeline Test Runner - Runs complete YouTube AI Factory cycle.

Usage:
    python scripts/run_pipeline.py --full          # Run full pipeline
    python scripts/run_pipeline.py --collect       # Only collect videos
    python scripts/run_pipeline.py --score         # Only score videos
    python scripts/run_pipeline.py --analyze       # Only analyze videos
    python scripts/run_pipeline.py --generate      # Only generate content
    python scripts/run_pipeline.py --dashboard     # Test dashboard API
"""

import argparse
import sys
import os
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()


def print_header(title: str):
    """Print a section header."""
    print("\n" + "=" * 60)
    print(f" {title}")
    print("=" * 60)


def print_step(step: str):
    """Print a step indicator."""
    print(f"\n>>> {step}")


def phase1_collect_videos(category: str = None):
    """Phase 1: Collect videos from YouTube."""
    print_header("Phase 1: Video Collection")

    from src.collectors.video_collector import VideoCollector

    collector = VideoCollector()

    if category:
        print_step(f"Collecting videos for category: {category}")
        new_count, existing_count = collector.collect_category_videos(category)
        print(f"  New videos: {new_count}")
        print(f"  Existing videos: {existing_count}")
    else:
        print_step("Collecting videos for all categories")
        results = collector.collect_all_categories()
        total_new = 0
        total_existing = 0
        for cat, (new, existing) in results.items():
            print(f"  {cat}: {new} new, {existing} existing")
            total_new += new
            total_existing += existing
        print(f"\n  Total: {total_new} new, {total_existing} existing")

    return True


def phase1_snapshot_stats():
    """Phase 1.5: Take stats snapshots."""
    print_header("Phase 1.5: Stats Snapshots")

    from src.collectors.video_collector import VideoCollector

    print_step("Taking stats snapshots for recent videos")
    collector = VideoCollector()
    count = collector.snapshot_tracked_videos(max_age_hours=72)
    print(f"  Created {count} snapshots")

    return True


def phase2_score_videos(category: str = None):
    """Phase 2: Calculate viral scores."""
    print_header("Phase 2: Viral Scoring")

    from src.analyzers.growth_calculator import GrowthCalculator
    from src.analyzers.viral_scorer import ViralScorer
    from src.config import get_settings

    settings = get_settings()

    print_step("Finding top growing videos")
    calculator = GrowthCalculator()
    video_ids = calculator.get_top_growing_videos(category=category, limit=50)
    print(f"  Found {len(video_ids)} candidates")

    if not video_ids:
        print("  No videos with enough data for scoring")
        return False

    print_step("Calculating viral scores")
    scorer = ViralScorer()
    scores = scorer.evaluate_batch(video_ids, store=True)

    # Show results
    threshold = settings.viral_score_threshold
    high_potential = [s for s in scores if s.total_score >= threshold]

    print(f"  Evaluated: {len(scores)} videos")
    print(f"  High potential (>= {threshold}): {len(high_potential)}")

    if scores:
        print("\n  Top 5 by viral score:")
        for score in sorted(scores, key=lambda x: x.total_score, reverse=True)[:5]:
            print(f"    {score.video_id}: {score.total_score:.1f}")

    return True


def phase3_analyze_videos(category: str = None):
    """Phase 3: Analyze video scripts (transcription + GPT analysis)."""
    print_header("Phase 3: Script Analysis")

    from src.database.connection import get_db_session
    from src.database.models import TrendingCandidate, Video, AnalysisStatus
    from src.config import get_settings

    settings = get_settings()

    # Get top candidates that haven't been analyzed
    print_step("Finding videos to analyze")

    with get_db_session() as session:
        query = (
            session.query(TrendingCandidate, Video)
            .join(Video, TrendingCandidate.video_id == Video.video_id)
            .filter(TrendingCandidate.viral_score >= settings.viral_score_threshold)
        )

        if category:
            query = query.filter(Video.category == category)

        results = query.order_by(TrendingCandidate.viral_score.desc()).limit(10).all()

        # Extract data within session context
        candidates = [
            {"video_id": video.video_id, "title": video.title}
            for _, video in results
        ]

    print(f"  Found {len(candidates)} high-potential videos to analyze")

    if not candidates:
        print("  No videos meet the viral score threshold for analysis")
        return False

    # For now, create analysis status entries (actual transcription would use Whisper API)
    print_step("Creating analysis queue entries")

    with get_db_session() as session:
        for video_data in candidates:
            existing = (
                session.query(AnalysisStatus)
                .filter(AnalysisStatus.video_id == video_data["video_id"])
                .first()
            )

            if not existing:
                status = AnalysisStatus(
                    video_id=video_data["video_id"],
                    whisper_status="pending",
                    hook_status="pending",
                    structure_status="pending",
                    overall_status="pending",
                )
                session.add(status)
                print(f"    Queued: {video_data['video_id']} - {video_data['title'][:50]}...")

        session.commit()

    print("\n  Note: Full transcription requires Whisper API processing")
    print("  Run the analysis worker to process the queue")

    return True


def phase5_generate_content(category: str = None):
    """Phase 5: Generate content candidates."""
    print_header("Phase 5: Content Generation")

    from src.database.connection import get_db_session
    from src.database.models import CandidateContent, PatternResult
    from src.config import get_settings, HOOK_TYPES

    settings = get_settings()

    print_step("Checking for pattern data")

    with get_db_session() as session:
        patterns = session.query(PatternResult).all()

    if not patterns:
        print("  No pattern data found - creating sample patterns")

        # Create sample pattern data for testing
        with get_db_session() as session:
            from datetime import date

            for cat in settings.categories_list[:3]:
                pattern = PatternResult(
                    category=cat,
                    analysis_date=date.today(),
                    top_hook_types={"prohibition": 0.3, "curiosity": 0.25, "promise": 0.2},
                    avg_cut_interval_seconds=3.5,
                    subtitle_usage="centered_bold",
                    first_frame_text_frequency=0.85,
                    analyzed_video_count=10,
                    raw_data={"sample": True},
                )
                session.add(pattern)
            session.commit()
        print("  Created sample pattern data")

    print_step("Generating content candidates")

    # Generate sample content candidates
    sample_topics = {
        "cooking": ["5-minute breakfast ideas", "One-pan dinner recipes", "Healthy meal prep"],
        "fitness": ["No equipment workouts", "5-minute ab routine", "Desk stretches"],
        "fortune": ["Side hustle ideas 2024", "Save money fast", "Passive income tips"],
        "productivity": ["Morning routine hacks", "Focus techniques", "Time blocking guide"],
        "tech": ["Hidden iPhone features", "AI tools for work", "Coding shortcuts"],
    }

    structures = [
        "hook→problem→solution→result→cta",
        "hook→story→lesson→cta",
        "hook→tip1→tip2→tip3→cta",
    ]

    with get_db_session() as session:
        generated_count = 0
        target_category = category or settings.categories_list[0]

        topics = sample_topics.get(target_category, ["General tips", "Quick guide"])

        for topic in topics:
            for hook_type in HOOK_TYPES[:3]:
                structure = structures[generated_count % len(structures)]

                content = CandidateContent(
                    category=target_category,
                    structure_template=structure,
                    hook_type=hook_type,
                    topic=topic,
                    title=f"{topic} - {hook_type.title()} Hook",
                    hook_text=f"Sample {hook_type} hook for {topic}",
                    script=f"This is a sample script for {topic} using {structure}.",
                    section_count=len(structure.split("→")),
                    has_cta=True,
                    generation_score=75.0 + (generated_count % 20),
                    status="draft",
                    content_metadata={"generated_by": "test_runner"},
                )
                session.add(content)
                generated_count += 1

        session.commit()

    print(f"  Generated {generated_count} content candidates")
    print(f"  Category: {target_category}")

    return True


def test_dashboard_api():
    """Test Phase 8 Dashboard API endpoints."""
    print_header("Phase 8: Dashboard API Test")

    import requests

    base_url = "http://localhost:8000"

    endpoints = [
        ("/health", "Health Check"),
        ("/api/v1/review/queue", "Content Queue"),
        ("/api/v1/governance/guardrail-limits", "Guardrail Limits"),
        ("/api/v1/governance/safety-rules", "Safety Rules"),
    ]

    print_step("Testing API endpoints")

    for endpoint, name in endpoints:
        try:
            response = requests.get(f"{base_url}{endpoint}", timeout=5)
            status = "OK" if response.status_code == 200 else f"ERROR ({response.status_code})"
            print(f"  {name}: {status}")

            if response.status_code == 200:
                data = response.json()
                if isinstance(data, dict):
                    print(f"    Keys: {list(data.keys())[:5]}")
                elif isinstance(data, list):
                    print(f"    Items: {len(data)}")
        except requests.exceptions.ConnectionError:
            print(f"  {name}: CONNECTION FAILED (is server running?)")
        except Exception as e:
            print(f"  {name}: ERROR - {e}")

    return True


def show_database_stats():
    """Show current database statistics."""
    print_header("Database Statistics")

    from src.database.connection import get_db_session
    from src.database.models import (
        Video, VideoSnapshot, TrendingCandidate,
        AnalysisStatus, Transcript, ScriptAnalysis,
        PatternResult, CandidateContent,
    )

    with get_db_session() as session:
        stats = {
            "Videos": session.query(Video).count(),
            "Snapshots": session.query(VideoSnapshot).count(),
            "Trending Candidates": session.query(TrendingCandidate).count(),
            "Analysis Statuses": session.query(AnalysisStatus).count(),
            "Transcripts": session.query(Transcript).count(),
            "Script Analyses": session.query(ScriptAnalysis).count(),
            "Pattern Results": session.query(PatternResult).count(),
            "Content Candidates": session.query(CandidateContent).count(),
        }

    print_step("Table row counts")
    for table, count in stats.items():
        print(f"  {table}: {count}")

    # Show category breakdown
    with get_db_session() as session:
        from sqlalchemy import func
        categories = (
            session.query(Video.category, func.count(Video.id))
            .group_by(Video.category)
            .all()
        )

    if categories:
        print_step("Videos by category")
        for cat, count in categories:
            print(f"  {cat or 'uncategorized'}: {count}")


def run_full_pipeline(category: str = None):
    """Run the complete pipeline."""
    print_header("FULL PIPELINE EXECUTION")
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    steps = [
        ("Collect Videos", lambda: phase1_collect_videos(category)),
        ("Take Snapshots", phase1_snapshot_stats),
        ("Score Videos", lambda: phase2_score_videos(category)),
        ("Analyze Videos", lambda: phase3_analyze_videos(category)),
        ("Generate Content", lambda: phase5_generate_content(category)),
        ("Database Stats", show_database_stats),
    ]

    results = []
    for name, func in steps:
        try:
            success = func()
            results.append((name, "SUCCESS" if success else "SKIPPED"))
        except Exception as e:
            print(f"\n  ERROR in {name}: {e}")
            results.append((name, f"FAILED: {e}"))

    # Summary
    print_header("PIPELINE SUMMARY")
    for name, status in results:
        print(f"  {name}: {status}")

    print(f"\nCompleted at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="YouTube AI Factory Pipeline Runner"
    )
    parser.add_argument("--full", action="store_true", help="Run full pipeline")
    parser.add_argument("--collect", action="store_true", help="Only collect videos")
    parser.add_argument("--snapshot", action="store_true", help="Only take snapshots")
    parser.add_argument("--score", action="store_true", help="Only score videos")
    parser.add_argument("--analyze", action="store_true", help="Only analyze videos")
    parser.add_argument("--generate", action="store_true", help="Only generate content")
    parser.add_argument("--dashboard", action="store_true", help="Test dashboard API")
    parser.add_argument("--stats", action="store_true", help="Show database stats")
    parser.add_argument("--category", type=str, help="Filter by category")

    args = parser.parse_args()

    # If no specific action, show help
    if not any([
        args.full, args.collect, args.snapshot, args.score,
        args.analyze, args.generate, args.dashboard, args.stats
    ]):
        parser.print_help()
        print("\nExamples:")
        print("  python scripts/run_pipeline.py --full")
        print("  python scripts/run_pipeline.py --collect --category cooking")
        print("  python scripts/run_pipeline.py --dashboard")
        return

    try:
        if args.full:
            run_full_pipeline(args.category)
        if args.collect:
            phase1_collect_videos(args.category)
        if args.snapshot:
            phase1_snapshot_stats()
        if args.score:
            phase2_score_videos(args.category)
        if args.analyze:
            phase3_analyze_videos(args.category)
        if args.generate:
            phase5_generate_content(args.category)
        if args.dashboard:
            test_dashboard_api()
        if args.stats:
            show_database_stats()
    except KeyboardInterrupt:
        print("\n\nPipeline interrupted by user")
    except Exception as e:
        print(f"\n\nPipeline error: {e}")
        raise


if __name__ == "__main__":
    main()
