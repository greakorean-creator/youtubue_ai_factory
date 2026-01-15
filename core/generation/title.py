"""
Title generation using GPT.
Generates compelling titles based on structure, hook type, and topic.
"""

from dataclasses import dataclass
from typing import List, Optional

from youtube_ai_factory.core.analysis.client import GPTClient


@dataclass
class TitleResult:
    """Result of title generation."""

    titles: List[str]
    hook_type: str
    topic: str
    structure: str


def generate_titles(
    client: GPTClient,
    category: str,
    topic: str,
    hook_type: str,
    structure: str,
    count: int = 5,
) -> Optional[TitleResult]:
    """
    Generate title candidates for a video.

    Args:
        client: GPT client instance
        category: Video category
        topic: Selected topic
        hook_type: Selected hook type
        structure: Selected structure template
        count: Number of titles to generate

    Returns:
        TitleResult or None if failed
    """
    system_prompt = (
        "You are a YouTube Shorts title specialist. Your task is to generate "
        "compelling titles that match the specified hook type exactly, promise "
        "value within the first 3 seconds, and create curiosity without clickbait. "
        "Return JSON only."
    )

    hook_definitions = """Hook Type Definitions:
- prohibition: "Don't do X until..." / "Stop doing X"
- promise: "I'll show you..." / "Here's how to..."
- curiosity: "You won't believe..." / "The secret to..."
- shock: "This changes everything" / "I was wrong about..."
- authority: "As a [expert]..." / "After [X years]..."
- question: "Want to know...?" / "Ever wondered...?"
- contrast: "Before vs After" / "X vs Y"
"""

    user_prompt = f"""Category: {category}
Topic: {topic}
Hook Type: {hook_type}
Structure: {structure}

{hook_definitions}

Generate {count} title candidates that:
- Use the exact hook type specified ({hook_type})
- Relate directly to the topic
- Imply a payoff within 60 seconds
- Are under 60 characters each

Return JSON with key: titles (array of strings)"""

    try:
        result = client.call_gpt(system_prompt, user_prompt)

        titles = result.get("titles", [])
        if not titles:
            return None

        return TitleResult(
            titles=titles[:count],
            hook_type=hook_type,
            topic=topic,
            structure=structure,
        )
    except Exception:
        return None


def validate_title(title: str, hook_type: str) -> bool:
    """
    Validate that a title matches the expected hook type.

    Args:
        title: Title to validate
        hook_type: Expected hook type

    Returns:
        True if valid, False otherwise
    """
    title_lower = title.lower()

    # Basic validation rules by hook type
    validation_rules = {
        "prohibition": ["don't", "stop", "never", "avoid", "quit"],
        "promise": ["i'll", "here's", "how to", "learn", "discover"],
        "curiosity": ["secret", "believe", "surprising", "hidden", "revealed"],
        "shock": ["change", "wrong", "actually", "truth", "real"],
        "authority": ["years", "expert", "professional", "as a", "my"],
        "question": ["?", "want", "ever", "do you", "have you"],
        "contrast": ["vs", "before", "after", "instead", "better"],
    }

    keywords = validation_rules.get(hook_type, [])
    if not keywords:
        return True  # Unknown hook type, pass validation

    return any(kw in title_lower for kw in keywords)
