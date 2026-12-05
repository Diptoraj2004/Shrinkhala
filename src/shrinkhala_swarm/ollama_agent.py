
"""Ollama-powered agent for Shrinkhala Component A."""

from typing import Any

from ollama import Client

from .core import AgentResult


def make_ollama_runner(
    model: str = "qwen2.5:3b",
):
    """Create an agent runner backed by a local Ollama model."""

    client = Client(host="http://localhost:11434")

    def run(task: str, context: dict[str, Any]) -> AgentResult:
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

        response = client.chat(
            model=model,
            messages=messages,
        )

        output = response.message.content

        if not isinstance(output, str) or not output.strip():
            raise ValueError("Ollama returned an empty response.")

        token_count = response.eval_count

        if token_count is None:
            raise ValueError(
                "Ollama did not return generated token usage."
            )

        return AgentResult(
            raw_output=output,
            token_count=token_count,
        )

    return run
