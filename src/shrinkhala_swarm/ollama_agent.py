"""Ollama-powered agent for Shrinkhala Component A."""

import json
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
                    "You are one participant in a sequential team discussion. "
                    "The agents share a task and build on one another's work. "
                    "Use earlier contributions as discussion context, add useful "
                    "information rather than repeating them, and keep the shared "
                    "task in view. Be accurate and concise."
                ),
            }
        ]
        directive = context.get("continuation_directive")
        if directive:
            messages.append(
                {"role": "system", "content": "Recovery directive: " + directive}
            )

        shared_context = context.get("shared_context")
        if isinstance(shared_context, dict) and shared_context:
            messages.append({
                "role": "system",
                "content": (
                    "Approved shared session context (non-sensitive fields): "
                    + json.dumps(shared_context, ensure_ascii=False, sort_keys=True)
                ),
            })

        for turn in context.get("prior_turns", []):
            speaker = turn.get("agent_id", "another agent")
            turn_id = turn.get("turn_id", "unknown")
            messages.append({
                "role": "user",
                "content": (
                    f"Earlier team contribution from {speaker} "
                    f"(turn {turn_id}):\n{turn['raw_output']}"
                ),
            })

        discussion_instruction = context.get(
            "discussion_instruction",
            "Contribute to the shared task and consider all earlier contributions.",
        )
        position = context.get("agent_position")
        count = context.get("agent_count")
        role_note = (
            f"Your position is agent {position + 1} of {count}. "
            if isinstance(position, int) and isinstance(count, int)
            else ""
        )
        messages.append({
            "role": "user",
            "content": (
                f"Shared task:\n{task}\n\n"
                f"Your discussion role:\n{role_note}{discussion_instruction}"
            ),
        })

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
