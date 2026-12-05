
"""OpenRouter-powered agent for Shrinkhala."""

import os
from typing import Any

import httpx

from .core import AgentResult


def make_openrouter_runner(
    model: str,
):
    """Create an agent runner using OpenRouter's API."""

    def run(task: str, context: dict[str, Any]) -> AgentResult:
        api_key = os.getenv("OPENROUTER_API_KEY")

        if not api_key:
            raise ValueError(
                "OPENROUTER_API_KEY is not configured."
            )

        messages = [
            {
                "role": "system",
                "content": (
                    "You are an AI agent in a multi-agent system. "
                    "Complete the assigned task accurately and concisely."
                ),
            }
        ]
        directive = context.get("continuation_directive")

        if directive:
            messages.append(
                {
                    "role": "system",
                    "content": (
                        "Recovery directive: " + directive
                    ),
                }
            )
        for turn in context.get("prior_turns", []):
            messages.append(
                {
                    "role": "user",
                    "content": turn["raw_output"],
                }
            )

        messages.append(
            {
                "role": "user",
                "content": task,
            }
        )

        response = httpx.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": messages,
                "stream": False,
                "max_tokens": 512,
            },
            timeout=60.0,
        )

        response.raise_for_status()
        data = response.json()
        finish_reason = data["choices"][0].get("finish_reason")

        if finish_reason == "length":
            raise ValueError(
                "OpenRouter response was truncated because the "
                "model reached its output-token limit."
            )

        output = data["choices"][0]["message"]["content"]

        if not isinstance(output, str) or not output.strip():
            raise ValueError(
                "OpenRouter returned an empty response."
            )

        usage = data.get("usage") or {}
        token_count = usage.get("completion_tokens")

        if (
            not isinstance(token_count, int)
            or isinstance(token_count, bool)
            or token_count < 0
        ):
            raise ValueError(
                "OpenRouter did not return valid generated token usage."
            )

        return AgentResult(
            raw_output=output,
            token_count=token_count,
        )

    return run
