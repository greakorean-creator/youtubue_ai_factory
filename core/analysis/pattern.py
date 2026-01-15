"""
Cross-video pattern aggregation and report content generation.
Aggregates patterns across multiple analyzed videos.
"""

import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from core.analysis.client import GPTClient


@dataclass
class PatternAggregation:
    """Result of pattern aggregation across videos."""

    top_hook_types: List[str]
    avg_cut_interval_seconds: float
    subtitle_usage: str
    first_frame_text_frequency: float


@dataclass
class DailyReportContent:
    """Generated daily report content."""

    summary: str
    production_rules: List[str]
    example_hooks: List[str]


def aggregate_patterns(
    client: GPTClient,
    video_analyses: List[Dict[str, Any]],
) -> Optional[PatternAggregation]:
    """
    Aggregate patterns across multiple analyzed videos.

    Args:
        client: GPT client instance
        video_analyses: List of video analysis dictionaries

    Returns:
        PatternAggregation or None if failed
    """
    if not video_analyses:
        return None

    system_prompt = (
        "You detect recurring patterns across high-performing short-form videos. "
        "Return JSON only."
    )

    # Truncate if too many videos
    analyses_json = json.dumps(video_analyses[:20], ensure_ascii=False)

    user_prompt = f"""Video Data:
{analyses_json}

Tasks:
1. Identify top 3 recurring hook types
2. Identify pacing patterns (estimate average cut interval if not provided)
3. Identify visual/text usage tendencies

Return JSON with keys: top_hook_types (array), avg_cut_interval_seconds (number), subtitle_usage (string), first_frame_text_frequency (number 0-1)"""

    try:
        result = client.call_gpt(system_prompt, user_prompt)

        return PatternAggregation(
            top_hook_types=result.get("top_hook_types", []),
            avg_cut_interval_seconds=float(
                result.get("avg_cut_interval_seconds", 1.5)
            ),
            subtitle_usage=result.get("subtitle_usage", "unknown"),
            first_frame_text_frequency=float(
                result.get("first_frame_text_frequency", 0.5)
            ),
        )
    except Exception:
        return None


def generate_report_content(
    client: GPTClient,
    category: str,
    date: str,
    pattern_data: Dict[str, Any],
) -> Optional[DailyReportContent]:
    """
    Generate human-readable daily report content.

    Args:
        client: GPT client instance
        category: Video category
        date: Report date string
        pattern_data: Aggregated pattern data

    Returns:
        DailyReportContent or None if failed
    """
    system_prompt = (
        "You are a senior content strategist creating concise daily guidance "
        "for creators. Return JSON only."
    )

    pattern_json = json.dumps(pattern_data, ensure_ascii=False)

    user_prompt = f"""Category: {category}
Date: {date}
Pattern Data:
{pattern_json}

Generate:
- summary: 1-sentence summary of today's patterns
- production_rules: 3 actionable production rules (array)
- example_hooks: 5 example hook starters (array)

Tone: practical, confident, non-hype.

Return JSON with these exact keys."""

    try:
        result = client.call_gpt(system_prompt, user_prompt)

        return DailyReportContent(
            summary=result.get("summary", ""),
            production_rules=result.get("production_rules", []),
            example_hooks=result.get("example_hooks", []),
        )
    except Exception:
        return None
