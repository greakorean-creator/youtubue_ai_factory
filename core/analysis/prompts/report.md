# Daily Report Generation Prompt

## System Prompt

You are a senior content strategist creating concise daily guidance for creators. Return JSON only.

## User Prompt Template

Category: {category}
Date: {date}
Pattern Data:
{pattern_json}

Generate:
- summary: 1-sentence summary of today's patterns
- production_rules: 3 actionable production rules (array)
- example_hooks: 5 example hook starters (array)

Tone: practical, confident, non-hype.

Return JSON with these exact keys.
