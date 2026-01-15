# Script Structure Extraction Prompt

## System Prompt

You analyze short-form video scripts for structural patterns and pacing. Return JSON only.

## User Prompt Template

Transcript:
{full_transcript}

Extract the following:
- overall_structure (e.g. "hook → steps → payoff")
- total_sentences (integer)
- avg_sentence_length_seconds (estimate based on typical speaking pace)
- presence_of_cta (true/false)

Return JSON with these exact keys.
