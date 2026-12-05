"""Real model execution with an optional mock fallback."""

import logging
from typing import Any

from .core import AgentResult
from .ollama_agent import make_ollama_runner

logger = logging.getLogger(__name__)

def make_fallback_runner(
    model: str = "qwen2.5:3b",
    use_real_model: bool = True,
    fallback_enabled: bool = True,
):
    real_runner = (
        make_ollama_runner(model=model)
        if use_real_model
        else None
    )

    def run(task: str, context: dict[str, Any]) -> AgentResult:
        if real_runner is not None:
            try:
                result = real_runner(task, context)

                return AgentResult(
                    raw_output=result.raw_output,
                    token_count=result.token_count,
                    actual_model=model,
                )

            except Exception as exc:
                if not fallback_enabled:
                    raise

                logger.warning(
                    "Real model failed (%s). Using mock fallback.",
                    type(exc).__name__,
                )

        output = (
            f"[Mock Fallback] Task={task!r}; "
            f"prior_turn_count="
            f"{len(context.get('prior_turns', []))}"
        )

        return AgentResult(
            raw_output=output,
            token_count=len(output.split()),
            actual_model="mock-model",
        )

    return run