"""
Reporting pipeline orchestration.

Execution order:
1. generate_report() - Generate daily reports for each category

Each function can be called in isolation.
"""


def generate_report(category: str = None, dry_run: bool = False):
    """Generate daily reports."""
    from src.config import get_settings
    from src.reporters.daily_report import DailyReportGenerator

    print(f"\n{'[DRY RUN] ' if dry_run else ''}Generating daily reports...")

    settings = get_settings()
    generator = DailyReportGenerator()

    categories = [category] if category else settings.categories_list

    if dry_run:
        print(f"Would generate reports for: {', '.join(categories)}")
        return

    for cat in categories:
        try:
            report = generator.generate_report(cat)
            if report:
                print(f"\nReport for '{cat}':")
                print(generator.format_report_text(report))
            else:
                print(f"No data for '{cat}'")
        except Exception as e:
            print(f"Error generating report for '{cat}': {e}")


def run_reporting_pipeline(category: str = None, dry_run: bool = False):
    """
    Run the full reporting pipeline.

    Execution order:
    1. generate_report

    Args:
        category: Optional category filter
        dry_run: If True, preview without executing
    """
    generate_report(category=category, dry_run=dry_run)
