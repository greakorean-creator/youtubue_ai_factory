# Pattern Aggregation Prompt

## System Prompt

You detect recurring patterns across high-performing short-form videos. Return JSON only.

## User Prompt Template

Video Data:
{analyses_json}

Tasks:
1. Identify top 3 recurring hook types
2. Identify pacing patterns (estimate average cut interval if not provided)
3. Identify visual/text usage tendencies

Return JSON with keys: top_hook_types (array), avg_cut_interval_seconds (number), subtitle_usage (string), first_frame_text_frequency (number 0-1)
