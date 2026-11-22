
"""Model provider selection for Shrinkhala."""

from typing import Any, Callable

from .core import AgentResult
from .ollama_agent import make_ollama_runner
from .openrouter_agent import make_openrouter_runner


AgentRunner = Callable[[str, dict[str, Any]], AgentResult]


def make_model_runner(
    provider: str = "ollama",
    model: str = "qwen2.5:3b",
) -> AgentRunner:
    """
    Select an AI model provider.

    Ollama is the default local provider.
    OpenRouter provides an optional cloud-based alternative.
    """

    provider = provider.strip().lower()

    if provider == "ollama":
        return make_ollama_runner(model=model)

    elif provider == "openrouter":
        return make_openrouter_runner(model=model)

    elif provider == "huggingface":
        raise NotImplementedError(
            "Hugging Face API integration is not implemented yet."
        )

    else:
        raise ValueError(
            f"Unsupported model provider: {provider}"
        )
