"""
Script generation using GPT.
Generates full scripts based on title, structure, and hook type.
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from youtube_ai_factory.core.analysis.client import GPTClient


@dataclass
class ScriptResult:
    """Result of script generation."""

    title: str
    hook_text: str
    body_sections: List[str]
    cta_text: str
    full_script: str
    total_word_count: int
    estimated_duration_seconds: int
    structure: str
    hook_type: str


def generate_script(
    client: GPTClient,
    category: str,
    title: str,
    topic: str,
    hook_type: str,
    structure: str,
) -> Optional[ScriptResult]:
    """
    Generate a full script for a video.

    Args:
        client: GPT client instance
        category: Video category
        title: Selected title
        topic: Selected topic
        hook_type: Selected hook type
        structure: Selected structure template

    Returns:
        ScriptResult or None if failed
    """
    system_prompt = (
        "You are a YouTube Shorts scriptwriter. Your task is to generate scripts "
        "that follow the exact structure provided, start with a hook matching the "
        "specified type, deliver value within 60 seconds, and include a clear "
        "call-to-action. Return JSON only."
    )

    hook_definitions = """Hook Type Definitions:
- prohibition: Start with "Don't..." or "Stop..."
- promise: Start with "I'll show you..." or "Here's..."
- curiosity: Start with intrigue or mystery
- shock: Start with surprising statement
- authority: Start with credentials
- question: Start with engaging question
- contrast: Start with comparison setup
"""

    user_prompt = f"""Category: {category}
Title: {title}
Topic: {topic}
Hook Type: {hook_type}
Structure: {structure}
Target Duration: 45-60 seconds

{hook_definitions}

Generate a complete script that:
- Starts with a {hook_type} hook (first 3 seconds)
- Follows the structure: {structure}
- Stays focused on the topic
- Ends with a strong CTA

Return JSON with keys:
- hook_text: The opening hook (first 3 seconds)
- body_sections: Array of script sections (strings)
- cta_text: The call-to-action
- total_word_count: Estimated word count (integer)
- estimated_duration_seconds: Estimated duration (integer)"""

    try:
        result = client.call_gpt(system_prompt, user_prompt)

        hook_text = result.get("hook_text", "")
        body_sections = result.get("body_sections", [])
        cta_text = result.get("cta_text", "")
        word_count = result.get("total_word_count", 0)
        duration = result.get("estimated_duration_seconds", 0)

        if not hook_text or not body_sections:
            return None

        # Assemble full script
        full_script = hook_text + "\n\n"
        full_script += "\n\n".join(body_sections)
        full_script += "\n\n" + cta_text

        return ScriptResult(
            title=title,
            hook_text=hook_text,
            body_sections=body_sections,
            cta_text=cta_text,
            full_script=full_script,
            total_word_count=word_count,
            estimated_duration_seconds=duration,
            structure=structure,
            hook_type=hook_type,
        )
    except Exception:
        return None


def validate_script(script: ScriptResult) -> Dict[str, Any]:
    """
    Validate that a script meets quality requirements.

    Args:
        script: ScriptResult to validate

    Returns:
        Dict with is_valid flag and any issues found
    """
    issues = []

    # Check hook presence
    if not script.hook_text or len(script.hook_text) < 10:
        issues.append("Hook text is missing or too short")

    # Check body sections
    if not script.body_sections or len(script.body_sections) < 2:
        issues.append("Body sections are missing or insufficient")

    # Check CTA
    if not script.cta_text:
        issues.append("CTA is missing")

    # Check duration
    if script.estimated_duration_seconds < 30:
        issues.append("Script too short (< 30 seconds)")
    elif script.estimated_duration_seconds > 70:
        issues.append("Script too long (> 70 seconds)")

    # Check word count
    if script.total_word_count < 50:
        issues.append("Word count too low (< 50 words)")
    elif script.total_word_count > 200:
        issues.append("Word count too high (> 200 words)")

    return {
        "is_valid": len(issues) == 0,
        "issues": issues,
        "word_count": script.total_word_count,
        "duration": script.estimated_duration_seconds,
    }
