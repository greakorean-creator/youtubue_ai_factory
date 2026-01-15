"""
Scoring pipeline orchestration.

Execution order:
1. collect_videos() - Discover and store new videos
2. snapshot_stats() - Take stats snapshots for tracked videos
3. evaluate_candidates() - Calculate viral scores and identify candidates

Each function can be called in isolation.
"""


def collect_videos(category: str = None, dry_run: bool = False):
    """Run video collection."""
    from src.collectors.video_collector import VideoCollector

    print(f"\n{'[DRY RUN] ' if dry_run else ''}Collecting videos...")

    if dry_run:
        print("Would collect videos for categories: cooking, fitness, fortune")
        return

    collector = VideoCollector()

    if category:
        new_count, updated_count = collector.collect_category_videos(category)
        print(f"Category '{category}': {new_count} new, {updated_count} existing")
    else:
        results = collector.collect_all_categories()
        for cat, (new, existing) in results.items():
            print(f"Category '{cat}': {new} new, {existing} existing")


def snapshot_stats(max_age_hours: int = 48, dry_run: bool = False):
    """Take stats snapshots."""
    from src.collectors.video_collector import VideoCollector

    print(f"\n{'[DRY RUN] ' if dry_run else ''}Taking stats snapshots...")

    if dry_run:
        print(f"Would snapshot stats for videos published in last {max_age_hours} hours")
        return

    collector = VideoCollector()
    count = collector.snapshot_tracked_videos(max_age_hours=max_age_hours)
    print(f"Created {count} snapshots")


def evaluate_candidates(category: str = None, dry_run: bool = False):
    """Evaluate viral candidates."""
    from src.analyzers.growth_calculator import GrowthCalculator
    from src.analyzers.viral_scorer import ViralScorer
    from src.config import get_settings

    print(f"\n{'[DRY RUN] ' if dry_run else ''}Evaluating viral candidates...")

    settings = get_settings()
    calculator = GrowthCalculator()
    scorer = ViralScorer()

    video_ids = calculator.get_top_growing_videos(category=category, limit=100)
    print(f"Found {len(video_ids)} videos to evaluate")

    if dry_run:
        print("Would calculate viral scores for these videos")
        return

    scores = scorer.evaluate_batch(video_ids, store=True)
    high_potential = [s for s in scores if s.total_score >= settings.viral_score_threshold]

    print(f"Evaluated {len(scores)} videos")
    print(f"High potential (score >= {settings.viral_score_threshold}): {len(high_potential)}")

    if scores:
        print("\nTop 5 scores:")
        for score in sorted(scores, key=lambda x: x.total_score, reverse=True)[:5]:
            print(f"  {score.video_id}: {score.total_score:.2f}")


def run_scoring_pipeline(category: str = None, dry_run: bool = False):
    """
    Run the full scoring pipeline.

    Execution order:
    1. collect_videos
    2. snapshot_stats
    3. evaluate_candidates

    Args:
        category: Optional category filter
        dry_run: If True, preview without executing
    """
    collect_videos(category=category, dry_run=dry_run)
    snapshot_stats(dry_run=dry_run)
    evaluate_candidates(category=category, dry_run=dry_run)
