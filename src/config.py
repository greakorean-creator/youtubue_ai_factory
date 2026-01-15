"""
Configuration settings for YouTube AI Factory.
"""

import os
from dataclasses import dataclass, field
from typing import List, Optional

# Hook type definitions
HOOK_TYPES = [
    "prohibition",  # "Don't do X" / "Stop doing X"
    "promise",      # "I'll show you" / "Here's how"
    "curiosity",    # "The secret that" / "You won't believe"
    "shock",        # "This changed everything" / "I was wrong about"
    "authority",    # "As a 10-year expert" / "After 1000 videos"
    "question",     # "Ever wondered why" / "What if I told you"
    "contrast",     # "Everyone does X but" / "The truth is"
]


@dataclass
class Settings:
    """Application settings."""

    # Database
    database_url: str = field(
        default_factory=lambda: os.environ.get(
            "DATABASE_URL",
            "postgresql://postgres:postgres@localhost:5432/youtube_ai_factory",
        )
    )

    # Redis
    redis_url: str = field(
        default_factory=lambda: os.environ.get(
            "REDIS_URL",
            "redis://localhost:6379/0",
        )
    )

    # OpenAI
    openai_api_key: str = field(
        default_factory=lambda: os.environ.get("OPENAI_API_KEY", "")
    )
    openai_model: str = field(
        default_factory=lambda: os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    )

    # YouTube API
    youtube_api_key: str = field(
        default_factory=lambda: os.environ.get("YOUTUBE_API_KEY", "")
    )

    # Categories
    categories: str = field(
        default_factory=lambda: os.environ.get(
            "CATEGORIES",
            "productivity,finance,tech,health,education",
        )
    )

    # Scoring thresholds
    viral_score_threshold: float = field(
        default_factory=lambda: float(os.environ.get("VIRAL_SCORE_THRESHOLD", "40"))
    )

    # Analysis settings
    analysis_top_n: int = field(
        default_factory=lambda: int(os.environ.get("ANALYSIS_TOP_N", "50"))
    )
    whisper_max_retries: int = field(
        default_factory=lambda: int(os.environ.get("WHISPER_MAX_RETRIES", "3"))
    )
    gpt_max_retries: int = field(
        default_factory=lambda: int(os.environ.get("GPT_MAX_RETRIES", "3"))
    )

    # Generation settings
    generation_batch_size: int = field(
        default_factory=lambda: int(os.environ.get("GENERATION_BATCH_SIZE", "3"))
    )
    titles_per_generation: int = field(
        default_factory=lambda: int(os.environ.get("TITLES_PER_GENERATION", "5"))
    )

    # Phase 6: Feedback settings
    feedback_snapshot_hours: List[int] = field(
        default_factory=lambda: [24, 48, 72]
    )
    min_hours_for_attribution: int = field(
        default_factory=lambda: int(os.environ.get("MIN_HOURS_FOR_ATTRIBUTION", "24"))
    )

    # Phase 4.5: Failure Feedback settings
    # IMPORTANT: Disabled by default - this system is dormant until explicitly enabled
    enable_failure_feedback: bool = field(
        default_factory=lambda: os.environ.get("ENABLE_FAILURE_FEEDBACK", "false").lower() == "true"
    )
    min_failure_samples: int = field(
        default_factory=lambda: int(os.environ.get("MIN_FAILURE_SAMPLES", "5"))
    )
    max_penalty_per_update: float = field(
        default_factory=lambda: float(os.environ.get("MAX_PENALTY_PER_UPDATE", "0.05"))
    )
    penalty_ema_alpha: float = field(
        default_factory=lambda: float(os.environ.get("PENALTY_EMA_ALPHA", "0.1"))
    )

    # Phase 7: Autonomous Selector settings
    # IMPORTANT: Disabled by default - requires explicit enabling
    # Shadow mode computes autonomous selections but doesn't apply them
    enable_autonomous_selector: bool = field(
        default_factory=lambda: os.environ.get("ENABLE_AUTONOMOUS_SELECTOR", "false").lower() == "true"
    )
    autonomous_selector_shadow_mode: bool = field(
        default_factory=lambda: os.environ.get("AUTONOMOUS_SELECTOR_SHADOW_MODE", "true").lower() == "true"
    )

    # Weight blending ratios for autonomous selector
    autonomous_viral_base_weight: float = field(
        default_factory=lambda: float(os.environ.get("AUTONOMOUS_VIRAL_BASE_WEIGHT", "0.3"))
    )
    autonomous_perf_blend_ratio: float = field(
        default_factory=lambda: float(os.environ.get("AUTONOMOUS_PERF_BLEND_RATIO", "0.5"))
    )
    autonomous_penalty_blend_ratio: float = field(
        default_factory=lambda: float(os.environ.get("AUTONOMOUS_PENALTY_BLEND_RATIO", "0.5"))
    )

    # Guardrail limits (non-negotiable safety bounds)
    max_penalty_impact_pct: float = field(
        default_factory=lambda: float(os.environ.get("MAX_PENALTY_IMPACT_PCT", "0.15"))
    )
    min_entity_exposure_pct: float = field(
        default_factory=lambda: float(os.environ.get("MIN_ENTITY_EXPOSURE_PCT", "0.05"))
    )
    max_entity_dominance_pct: float = field(
        default_factory=lambda: float(os.environ.get("MAX_ENTITY_DOMINANCE_PCT", "0.40"))
    )

    # Exploration settings
    autonomous_exploration_rate: float = field(
        default_factory=lambda: float(os.environ.get("AUTONOMOUS_EXPLORATION_RATE", "0.10"))
    )
    autonomous_exploration_mode: str = field(
        default_factory=lambda: os.environ.get("AUTONOMOUS_EXPLORATION_MODE", "softmax_floor")
    )

    # Minimum samples required before autonomous selection kicks in
    min_samples_for_autonomous: int = field(
        default_factory=lambda: int(os.environ.get("MIN_SAMPLES_FOR_AUTONOMOUS", "10"))
    )

    @property
    def categories_list(self) -> List[str]:
        """Get categories as a list."""
        return [c.strip() for c in self.categories.split(",") if c.strip()]


_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get or create settings instance."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reload_settings() -> Settings:
    """Force reload settings from environment."""
    global _settings
    _settings = Settings()
    return _settings
