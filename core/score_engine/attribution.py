"""
Performance Attribution Engine.

Attributes performance outcomes (NPS) to content elements:
- Structure templates (40%)
- Hook types (40%)
- Title patterns (20%)

Uses Exponential Moving Average (EMA) for score updates to:
- Smooth out noise from individual videos
- Gradually phase out old performance data
- Prevent oscillation from single viral/flop videos
"""

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Dict, Any, List, Tuple


@dataclass
class AttributionSplit:
    """Configurable attribution weights."""

    structure: float = 0.40
    hook: float = 0.40
    title: float = 0.20

    def validate(self) -> bool:
        """Validate that splits sum to 1.0."""
        total = self.structure + self.hook + self.title
        return abs(total - 1.0) < 0.001

    @classmethod
    def from_config(cls, config: Optional[Dict[str, float]] = None) -> "AttributionSplit":
        """Create splits from config dict."""
        if config is None:
            return cls()
        return cls(
            structure=config.get("attribution_structure", 0.40),
            hook=config.get("attribution_hook", 0.40),
            title=config.get("attribution_title", 0.20),
        )


@dataclass
class AttributionResult:
    """Result of attribution calculation for a single video."""

    video_id: str
    nps_score: float
    category: str

    # Attributed credits
    structure_template: str
    structure_credit: float
    hook_type: str
    hook_credit: float
    title_pattern: str
    title_credit: float

    # Metadata
    is_outlier: bool = False
    outlier_reason: Optional[str] = None


@dataclass
class ScoreUpdate:
    """Represents a score update to be applied."""

    entity_type: str  # "structure", "hook", or "title"
    category: str
    entity_key: str  # The template/type/pattern identifier
    old_score: float
    new_score: float
    credit_applied: float
    sample_count: int
    confidence: float


def calculate_attribution(
    video_id: str,
    nps_score: float,
    category: str,
    structure_template: str,
    hook_type: str,
    title: str,
    split: Optional[AttributionSplit] = None,
) -> AttributionResult:
    """
    Calculate attribution credits for a video's performance.

    Args:
        video_id: Video ID
        nps_score: Normalized Performance Score (0-100)
        category: Content category
        structure_template: Structure template used
        hook_type: Hook type used
        title: Video title (for pattern extraction)
        split: Optional custom attribution split

    Returns:
        AttributionResult with credit breakdown
    """
    if split is None:
        split = AttributionSplit()

    # Extract title pattern signature
    title_pattern = extract_title_pattern(title)

    # Calculate credits (centered around 50 as neutral)
    # Scores above 50 give positive credit, below 50 give negative credit
    credit_base = nps_score - 50  # Range: -50 to +50

    structure_credit = credit_base * split.structure
    hook_credit = credit_base * split.hook
    title_credit = credit_base * split.title

    return AttributionResult(
        video_id=video_id,
        nps_score=nps_score,
        category=category,
        structure_template=structure_template,
        structure_credit=round(structure_credit, 4),
        hook_type=hook_type,
        hook_credit=round(hook_credit, 4),
        title_pattern=title_pattern,
        title_credit=round(title_credit, 4),
    )


def extract_title_pattern(title: str) -> str:
    """
    Extract a pattern signature from a title.

    Patterns are normalized representations that capture title structure
    without specific content, enabling pattern-based learning.

    Examples:
        "Don't do THIS before..." -> "prohibition_imperative_caps"
        "I tried X for 30 days" -> "first_person_duration_experiment"
        "The secret to..." -> "revelation_promise"

    Args:
        title: Raw video title

    Returns:
        Pattern signature string
    """
    title_lower = title.lower()
    patterns = []

    # Detect prohibition patterns
    if any(word in title_lower for word in ["don't", "dont", "never", "stop", "avoid"]):
        patterns.append("prohibition")

    # Detect promise/revelation patterns
    if any(word in title_lower for word in ["secret", "truth", "real reason", "actually"]):
        patterns.append("revelation")

    # Detect first-person perspective
    if any(word in title_lower for word in ["i ", "my ", "i'm", "i've"]):
        patterns.append("first_person")

    # Detect question format
    if "?" in title or any(word in title_lower for word in ["why ", "how ", "what ", "when "]):
        patterns.append("question")

    # Detect imperative/command
    if title_lower.startswith(("do ", "try ", "watch ", "see ", "check ")):
        patterns.append("imperative")

    # Detect numbered lists
    if re.search(r"\d+\s*(things?|ways?|tips?|tricks?|steps?|reasons?)", title_lower):
        patterns.append("numbered_list")

    # Detect time-based hooks
    if re.search(r"\d+\s*(days?|hours?|minutes?|seconds?|weeks?|months?|years?)", title_lower):
        patterns.append("time_based")

    # Detect caps emphasis
    caps_words = len(re.findall(r"\b[A-Z]{2,}\b", title))
    if caps_words >= 1:
        patterns.append("caps_emphasis")

    # Detect short/punchy (under 40 chars)
    if len(title) < 40:
        patterns.append("short_punchy")

    # Detect ellipsis/cliffhanger
    if "..." in title or title.endswith(("...", "…")):
        patterns.append("cliffhanger")

    # If no patterns detected, use generic
    if not patterns:
        patterns.append("standard")

    return "_".join(sorted(patterns))


def update_score_ema(
    current_score: float,
    credit: float,
    sample_count: int,
    alpha: float = 0.1,
    max_change: float = 10.0,
) -> Tuple[float, float]:
    """
    Update a score using Exponential Moving Average.

    EMA provides smooth updates that:
    - Weight recent data more heavily
    - Gradually forget old data
    - Prevent large oscillations

    Formula:
        new_score = current_score + alpha * (target - current_score)

    Where target = current_score + credit (capped)

    Args:
        current_score: Current score value (0-100)
        credit: Credit to apply (can be negative)
        sample_count: Number of samples so far
        alpha: EMA learning rate (0.1 = 10% new, 90% old)
        max_change: Maximum score change per update

    Returns:
        Tuple of (new_score, actual_change)
    """
    # Cap the credit to prevent wild swings
    capped_credit = max(-max_change, min(max_change, credit))

    # Target score if we applied full credit
    target = current_score + capped_credit

    # Clamp target to valid range
    target = max(0.0, min(100.0, target))

    # Apply EMA update
    # For first few samples, use higher alpha to establish baseline
    effective_alpha = min(0.5, alpha * (1 + 5 / (sample_count + 1)))

    new_score = current_score + effective_alpha * (target - current_score)

    # Clamp final score
    new_score = max(0.0, min(100.0, new_score))
    actual_change = new_score - current_score

    return round(new_score, 4), round(actual_change, 4)


def apply_staleness_decay(
    current_score: float,
    days_since_update: int,
    decay_start_days: int = 30,
    decay_rate: float = 0.02,
    floor_score: float = 50.0,
) -> float:
    """
    Apply decay to stale scores that haven't been updated recently.

    Stale entities gradually drift toward neutral (50) to:
    - Prevent outdated patterns from dominating selection
    - Allow new patterns to compete fairly
    - Reflect uncertainty from lack of recent data

    Args:
        current_score: Current score value
        days_since_update: Days since last update
        decay_start_days: Days before decay begins
        decay_rate: Rate of decay per day after threshold
        floor_score: Score to decay toward (neutral)

    Returns:
        Decayed score
    """
    if days_since_update <= decay_start_days:
        return current_score

    days_decaying = days_since_update - decay_start_days

    # Decay toward floor (50)
    decay_factor = decay_rate * days_decaying
    decay_factor = min(1.0, decay_factor)  # Cap at full decay

    new_score = current_score + decay_factor * (floor_score - current_score)

    return round(new_score, 4)


def detect_outlier(
    nps_score: float,
    category_mean: float,
    category_std: float,
    threshold_std: float = 3.0,
) -> Tuple[bool, Optional[str]]:
    """
    Detect if a performance score is an outlier.

    Outliers are excluded from attribution to prevent:
    - Single viral videos from over-weighting patterns
    - Complete flops from over-penalizing patterns
    - Statistical noise from corrupting learned weights

    Args:
        nps_score: The NPS score to check
        category_mean: Mean NPS for the category
        category_std: Standard deviation for the category
        threshold_std: Number of std deviations for outlier

    Returns:
        Tuple of (is_outlier, reason)
    """
    if category_std <= 0:
        return False, None

    z_score = abs(nps_score - category_mean) / category_std

    if z_score > threshold_std:
        direction = "above" if nps_score > category_mean else "below"
        return True, f"NPS {z_score:.1f} std {direction} mean"

    return False, None


def batch_attribute(
    videos: List[Dict[str, Any]],
    split: Optional[AttributionSplit] = None,
    category_stats: Optional[Dict[str, Tuple[float, float]]] = None,
    outlier_threshold: float = 3.0,
) -> List[AttributionResult]:
    """
    Calculate attribution for a batch of videos.

    Args:
        videos: List of video dicts with keys:
            - video_id, nps_score, category
            - structure_template, hook_type, title
        split: Optional custom attribution split
        category_stats: Optional dict of category -> (mean, std) for outlier detection
        outlier_threshold: Std threshold for outlier detection

    Returns:
        List of AttributionResult objects
    """
    results = []

    for video in videos:
        result = calculate_attribution(
            video_id=video["video_id"],
            nps_score=video["nps_score"],
            category=video["category"],
            structure_template=video["structure_template"],
            hook_type=video["hook_type"],
            title=video["title"],
            split=split,
        )

        # Check for outliers if stats provided
        if category_stats and video["category"] in category_stats:
            mean, std = category_stats[video["category"]]
            is_outlier, reason = detect_outlier(
                video["nps_score"], mean, std, outlier_threshold
            )
            result.is_outlier = is_outlier
            result.outlier_reason = reason

        results.append(result)

    return results


def aggregate_credits(
    attributions: List[AttributionResult],
    exclude_outliers: bool = True,
) -> Dict[str, Dict[str, float]]:
    """
    Aggregate credits by entity across multiple attributions.

    Args:
        attributions: List of AttributionResult objects
        exclude_outliers: Whether to exclude outlier videos

    Returns:
        Dict with structure:
            {
                "structure": {template: total_credit, ...},
                "hook": {hook_type: total_credit, ...},
                "title": {pattern: total_credit, ...},
            }
    """
    aggregated = {
        "structure": {},
        "hook": {},
        "title": {},
    }

    for attr in attributions:
        if exclude_outliers and attr.is_outlier:
            continue

        # Aggregate by category_entity
        struct_key = f"{attr.category}:{attr.structure_template}"
        hook_key = f"{attr.category}:{attr.hook_type}"
        title_key = f"{attr.category}:{attr.title_pattern}"

        aggregated["structure"][struct_key] = (
            aggregated["structure"].get(struct_key, 0.0) + attr.structure_credit
        )
        aggregated["hook"][hook_key] = (
            aggregated["hook"].get(hook_key, 0.0) + attr.hook_credit
        )
        aggregated["title"][title_key] = (
            aggregated["title"].get(title_key, 0.0) + attr.title_credit
        )

    return aggregated


def get_attribution_summary(result: AttributionResult) -> str:
    """
    Get human-readable summary of attribution result.

    Args:
        result: AttributionResult to summarize

    Returns:
        Summary string
    """
    lines = [
        f"Video: {result.video_id}",
        f"NPS: {result.nps_score:.1f}",
        f"  Structure ({result.structure_template}): {result.structure_credit:+.2f}",
        f"  Hook ({result.hook_type}): {result.hook_credit:+.2f}",
        f"  Title ({result.title_pattern}): {result.title_credit:+.2f}",
    ]

    if result.is_outlier:
        lines.append(f"  [OUTLIER: {result.outlier_reason}]")

    return "\n".join(lines)
