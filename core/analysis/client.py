"""
Shared GPT client for analysis modules.
Provides the core API wrapper used by all analysis functions.
"""

import json
from typing import Any, Dict, Optional

from openai import OpenAI
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)


# System role for all prompts
SYSTEM_ROLE = (
    "You are a professional short-form video analyst specializing in "
    "YouTube Shorts and TikTok growth mechanics. You think in patterns, "
    "structures, and measurable audience behavior."
)


class GPTClient:
    """
    Shared GPT client for analysis operations.
    Implements structured JSON outputs with retry logic.
    """

    def __init__(self, api_key: str, model: str = "gpt-4o-mini"):
        """
        Initialize GPT client.

        Args:
            api_key: OpenAI API key
            model: Model name to use
        """
        self.client = OpenAI(api_key=api_key)
        self.model = model

    @retry(
        retry=retry_if_exception_type(Exception),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
    )
    def call_gpt(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> Dict[str, Any]:
        """
        Make a GPT API call with JSON response format.

        Args:
            system_prompt: System role message
            user_prompt: User message

        Returns:
            Parsed JSON response
        """
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,  # Low temperature for consistency
            max_tokens=1000,
        )

        content = response.choices[0].message.content
        result = json.loads(content)

        return result


# Module-level client instance (lazy initialization)
_client: Optional[GPTClient] = None


def get_client(api_key: str, model: str = "gpt-4o-mini") -> GPTClient:
    """
    Get or create the shared GPT client.

    Args:
        api_key: OpenAI API key
        model: Model name to use

    Returns:
        GPTClient instance
    """
    global _client
    if _client is None:
        _client = GPTClient(api_key=api_key, model=model)
    return _client
