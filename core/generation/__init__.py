"""Content generation modules."""

from youtube_ai_factory.core.generation.selector import (
    SelectionResult,
    select_generation_inputs,
    select_hook_type,
    select_structure,
    select_topic,
)
from youtube_ai_factory.core.generation.title import (
    TitleResult,
    generate_titles,
    validate_title,
)
from youtube_ai_factory.core.generation.script import (
    ScriptResult,
    generate_script,
    validate_script,
)

__all__ = [
    # selector
    "SelectionResult",
    "select_generation_inputs",
    "select_structure",
    "select_hook_type",
    "select_topic",
    # title
    "TitleResult",
    "generate_titles",
    "validate_title",
    # script
    "ScriptResult",
    "generate_script",
    "validate_script",
]
