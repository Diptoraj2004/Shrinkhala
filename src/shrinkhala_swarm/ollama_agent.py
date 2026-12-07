"""Ollama-powered agent for Shrinkhala Component A."""

import os
from typing import Any

from ollama import Client

from .core import AgentResult


def make_ollama_runner(
    model: str = "qwen2.5:3b",
    *,
    host: str | None = None,
    options: dict[str, Any] | None = None,
):
    """Create a strict local Ollama runner; model/server failures are raised."""
    if not isinstance(model, str) or not model.strip():
        raise ValueError("model must be a non-empty Ollama model tag")

    client = Client(
        host=host or os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    )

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
                {"role": "system", "content": "Recovery directive: " + directive}
            )

        for turn in context.get("prior_turns", []):
            messages.append({"role": "user", "content": turn["raw_output"]})

        messages.append({"role": "user", "content": task})

        call_args = {"model": model, "messages": messages}
        if options is not None:
            call_args["options"] = options
        response = client.chat(**call_args)

        output = response.message.content
        if not isinstance(output, str) or not output.strip():
            raise ValueError("Ollama returned an empty response.")

        token_count = response.eval_count
        if token_count is None:
            raise ValueError("Ollama did not return generated token usage.")

        return AgentResult(
            raw_output=output,
            token_count=token_count,
            actual_model=model,
        )

    return run
