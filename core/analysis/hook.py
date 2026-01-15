"""
Hook extraction and classification.
Analyzes the opening hook of short-form videos.
"""

from dataclasses import dataclass
from typing import Optional

from core.analysis.client import GPTClient


@dataclass
class HookClassification:
    """Result of hook classification."""

    hook_text: str
    hook_type: str
    confidence: float


def analyze_hook(
    client: GPTClient,
    title: str,
    hook_transcript: str,
    hook_types: list,
) -> Optional[HookClassification]:
    """
    Classify the opening hook of a video.

    Args:
        client: GPT client instance
        title: Video title
        hook_transcript: First 5 seconds transcript
        hook_types: List of valid hook type names

    Returns:
        HookClassification or None if failed
    """
    if not hook_transcript or not hook_transcript.strip():
        return None

    system_prompt = (
        "You are a short-form video hook analyst. Your task is to classify "
        "hooks by structural intent, not wording. Return JSON only."
    )

    hook_types_str = ", ".join(hook_types)
    user_prompt = f"""Title: {title}
Opening Transcript (first 5s): {hook_transcript}

Classify the hook using the schema below.
If unclear, choose the closest type.

Hook Types: {hook_types_str}

Return JSON with keys: hook_text, hook_type, confidence (0-1)"""

    try:
        result = client.call_gpt(system_prompt, user_prompt)

        return HookClassification(
            hook_text=result.get("hook_text", hook_transcript[:50]),
            hook_type=result.get("hook_type", "unknown"),
            confidence=float(result.get("confidence", 0.5)),
        )
    except Exception:
        return None
