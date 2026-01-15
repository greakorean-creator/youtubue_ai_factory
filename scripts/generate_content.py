"""
GPT Content Generation Test Script.

Generates actual content using OpenAI GPT based on analyzed patterns.

Usage:
    python scripts/generate_content.py --category productivity --count 3
    python scripts/generate_content.py --topic "morning routine tips"
"""

import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from datetime import datetime
from typing import List, Dict, Any, Optional

from src.database.connection import get_db_session
from src.database.models import (
    CandidateContent, PatternResult, TrendingCandidate, Video
)
from src.config import get_settings, HOOK_TYPES


def get_gpt_client():
    """Initialize GPT client."""
    from core.analysis.client import GPTClient

    settings = get_settings()
    api_key = settings.openai_api_key or os.environ.get("OPENAI_API_KEY")

    if not api_key:
        raise ValueError("OPENAI_API_KEY not configured in .env")

    model = settings.openai_model or "gpt-4o-mini"
    print(f"Using model: {model}")

    return GPTClient(api_key=api_key, model=model)


def get_trending_topics(category: str, limit: int = 10) -> List[Dict]:
    """Get trending topics from high-scoring videos."""
    with get_db_session() as session:
        results = (
            session.query(Video, TrendingCandidate)
            .join(TrendingCandidate, Video.video_id == TrendingCandidate.video_id)
            .filter(Video.category == category)
            .order_by(TrendingCandidate.viral_score.desc())
            .limit(limit)
            .all()
        )

        return [
            {
                "title": video.title,
                "viral_score": candidate.viral_score,
                "video_id": video.video_id,
            }
            for video, candidate in results
        ]


def generate_topic_ideas(client, category: str, trending_titles: List[str]) -> List[str]:
    """Use GPT to generate topic ideas based on trending content."""
    print("\n>>> Generating topic ideas with GPT...")

    system_prompt = (
        "You are a YouTube Shorts content strategist. Generate unique topic ideas "
        "that could go viral based on current trending patterns. Return JSON only."
    )

    user_prompt = f"""Category: {category}

Current trending video titles in this category:
{chr(10).join(f'- {t}' for t in trending_titles[:10])}

Based on these trends, generate 5 NEW unique topic ideas that:
1. Follow similar patterns but are NOT copies
2. Would appeal to the same audience
3. Can be covered in 60 seconds or less
4. Have viral potential

Return JSON with key "topics" containing array of 5 topic strings.
Example: {{"topics": ["topic 1", "topic 2", ...]}}"""

    try:
        result = client.call_gpt(system_prompt, user_prompt)
        topics = result.get("topics", [])
        print(f"  Generated {len(topics)} topic ideas")
        return topics
    except Exception as e:
        print(f"  Error generating topics: {e}")
        return []


def generate_titles(client, category: str, topic: str, hook_type: str) -> List[str]:
    """Use GPT to generate viral titles."""
    print(f"\n>>> Generating titles for: {topic}")

    system_prompt = (
        "You are a YouTube Shorts title expert. Create attention-grabbing titles "
        "that maximize click-through rate. Return JSON only."
    )

    hook_patterns = {
        "prohibition": "Don't..., Stop..., Never...",
        "promise": "I'll show you..., Here's how..., The secret to...",
        "curiosity": "The truth about..., What nobody tells you..., Why...",
        "shock": "I was wrong about..., This changed everything...",
        "authority": "As a [expert]..., After [X] years...",
        "question": "Ever wondered...?, What if...?",
        "contrast": "Everyone does X but..., The real truth is...",
    }

    user_prompt = f"""Category: {category}
Topic: {topic}
Hook Type: {hook_type}
Hook Patterns: {hook_patterns.get(hook_type, '')}

Generate 5 viral title options that:
1. Use the {hook_type} hook pattern
2. Are under 60 characters
3. Create curiosity or urgency
4. Would make someone stop scrolling

Return JSON with key "titles" containing array of 5 title strings.
Example: {{"titles": ["title 1", "title 2", ...]}}"""

    try:
        result = client.call_gpt(system_prompt, user_prompt)
        titles = result.get("titles", [])
        print(f"  Generated {len(titles)} titles")
        for i, t in enumerate(titles[:3], 1):
            print(f"    {i}. {t}")
        return titles
    except Exception as e:
        print(f"  Error generating titles: {e}")
        return []


def generate_script(client, category: str, title: str, topic: str,
                    hook_type: str, structure: str) -> Optional[Dict]:
    """Use GPT to generate a full script."""
    print(f"\n>>> Generating script for: {title[:50]}...")

    system_prompt = (
        "You are a YouTube Shorts scriptwriter. Generate engaging, fast-paced "
        "scripts that hook viewers in the first 3 seconds and deliver value "
        "within 60 seconds. Return JSON only."
    )

    user_prompt = f"""Category: {category}
Title: {title}
Topic: {topic}
Hook Type: {hook_type}
Structure: {structure}
Target Duration: 45-55 seconds (approximately 120-150 words)

Generate a complete script following this structure: {structure}

The script MUST:
1. Start with a powerful {hook_type} hook (first 3 seconds, ~10 words)
2. Follow the exact structure provided
3. Be conversational and energetic
4. End with a clear call-to-action

Return JSON with these keys:
- hook_text: Opening hook (first 3 seconds)
- body_sections: Array of script sections (one per structure element)
- cta_text: Call-to-action ending
- full_script: Complete script as one string
- word_count: Total word count (integer)
- duration_seconds: Estimated duration (integer)"""

    try:
        result = client.call_gpt(system_prompt, user_prompt)

        if result.get("hook_text") and result.get("body_sections"):
            print(f"  ✓ Script generated ({result.get('word_count', 0)} words, "
                  f"~{result.get('duration_seconds', 0)}s)")
            print(f"  Hook: {result['hook_text'][:60]}...")
            return result
        else:
            print("  ✗ Script generation failed - missing required fields")
            return None
    except Exception as e:
        print(f"  ✗ Error generating script: {e}")
        return None


def save_content(category: str, topic: str, title: str, hook_type: str,
                 structure: str, script_data: Dict) -> int:
    """Save generated content to database."""
    with get_db_session() as session:
        content = CandidateContent(
            category=category,
            structure_template=structure,
            hook_type=hook_type,
            topic=topic,
            title=title,
            hook_text=script_data.get("hook_text", ""),
            script=script_data.get("full_script", ""),
            section_count=len(script_data.get("body_sections", [])),
            has_cta=bool(script_data.get("cta_text")),
            generation_score=85.0,  # Base score for GPT-generated content
            status="draft",
            content_metadata={
                "generated_by": "gpt",
                "generated_at": datetime.utcnow().isoformat(),
                "word_count": script_data.get("word_count"),
                "duration_seconds": script_data.get("duration_seconds"),
                "body_sections": script_data.get("body_sections"),
                "cta_text": script_data.get("cta_text"),
            },
        )
        session.add(content)
        session.commit()

        return content.id


def run_generation(category: str, count: int = 3, topic: str = None):
    """Run the full content generation pipeline."""
    print("=" * 60)
    print(" GPT CONTENT GENERATION")
    print("=" * 60)
    print(f"Category: {category}")
    print(f"Target count: {count}")
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # Initialize GPT client
    client = get_gpt_client()

    # Get trending topics for inspiration
    trending = get_trending_topics(category)
    trending_titles = [t["title"] for t in trending]

    if not trending_titles:
        print("\n⚠ No trending videos found. Using generic approach.")
        trending_titles = [f"Popular {category} tips", f"Quick {category} guide"]
    else:
        print(f"\nFound {len(trending_titles)} trending videos for inspiration")

    # Generate topic ideas (or use provided topic)
    if topic:
        topics = [topic]
        print(f"\nUsing provided topic: {topic}")
    else:
        topics = generate_topic_ideas(client, category, trending_titles)
        if not topics:
            topics = [f"Quick {category} tips", f"Best {category} hacks"]

    # Select structures and hooks
    structures = [
        "hook→problem→solution→result→cta",
        "hook→tip1→tip2→tip3→cta",
        "hook→story→lesson→cta",
    ]

    generated_count = 0
    generated_ids = []

    for i, topic in enumerate(topics[:count]):
        print(f"\n{'='*60}")
        print(f" GENERATING CONTENT {i+1}/{min(count, len(topics))}")
        print(f"{'='*60}")
        print(f"Topic: {topic}")

        # Select hook type and structure
        hook_type = HOOK_TYPES[i % len(HOOK_TYPES)]
        structure = structures[i % len(structures)]

        print(f"Hook Type: {hook_type}")
        print(f"Structure: {structure}")

        # Generate titles
        titles = generate_titles(client, category, topic, hook_type)
        if not titles:
            print("  ✗ Failed to generate titles, skipping...")
            continue

        title = titles[0]  # Use best title

        # Generate script
        script_data = generate_script(
            client, category, title, topic, hook_type, structure
        )

        if not script_data:
            print("  ✗ Failed to generate script, skipping...")
            continue

        # Save to database
        content_id = save_content(
            category, topic, title, hook_type, structure, script_data
        )

        print(f"\n  ✓ SAVED as content ID: {content_id}")
        generated_count += 1
        generated_ids.append(content_id)

    # Summary
    print("\n" + "=" * 60)
    print(" GENERATION SUMMARY")
    print("=" * 60)
    print(f"Requested: {count}")
    print(f"Generated: {generated_count}")
    print(f"Content IDs: {generated_ids}")
    print(f"Completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    if generated_ids:
        print(f"\nView generated content:")
        print(f"  curl http://localhost:8000/api/v1/review/queue")
        for cid in generated_ids:
            print(f"  curl http://localhost:8000/api/v1/review/content/{cid}")

    return generated_ids


def main():
    parser = argparse.ArgumentParser(description="GPT Content Generation")
    parser.add_argument("--category", type=str, default="productivity",
                        help="Content category")
    parser.add_argument("--count", type=int, default=3,
                        help="Number of content pieces to generate")
    parser.add_argument("--topic", type=str, default=None,
                        help="Specific topic to generate content for")

    args = parser.parse_args()

    try:
        run_generation(
            category=args.category,
            count=args.count,
            topic=args.topic,
        )
    except KeyboardInterrupt:
        print("\n\nGeneration interrupted by user")
    except Exception as e:
        print(f"\n\nGeneration error: {e}")
        raise


if __name__ == "__main__":
    main()
