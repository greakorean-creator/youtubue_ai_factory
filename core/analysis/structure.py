"""
Script structure analysis.
Extracts structural patterns from video transcripts.
"""

from dataclasses import dataclass
from typing import Optional

from core.analysis.client import GPTClient


@dataclass
class ScriptStructure:
    """Result of script structure extraction."""

    overall_structure: str
    total_sentences: int
    avg_sentence_length_seconds: float
    presence_of_cta: bool


def analyze_structure(
    client: GPTClient,
    full_transcript: str,
) -> Optional[ScriptStructure]:
    """
    Extract structural patterns from full transcript.

    Args:
        client: GPT client instance
        full_transcript: Complete video transcript

    Returns:
        ScriptStructure or None if failed
    """
    if not full_transcript or not full_transcript.strip():
        return None

    system_prompt = (
        "You analyze short-form video scripts for structural patterns and pacing. "
        "Return JSON only."
    )

    user_prompt = f"""Transcript:
{full_transcript}

Extract the following:
- overall_structure (e.g. "hook → steps → payoff")
- total_sentences (integer)
- avg_sentence_length_seconds (estimate based on typical speaking pace)
- presence_of_cta (true/false)

Return JSON with these exact keys."""

    try:
        result = client.call_gpt(system_prompt, user_prompt)

        return ScriptStructure(
            overall_structure=result.get("overall_structure", "unknown"),
            total_sentences=int(result.get("total_sentences", 0)),
            avg_sentence_length_seconds=float(
                result.get("avg_sentence_length_seconds", 0)
            ),
            presence_of_cta=bool(result.get("presence_of_cta", False)),
        )
    except Exception:
        return None
