
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from shrinkhala_swarm.core import AgentResult
from shrinkhala_swarm.ollama_agent import make_ollama_runner


def fake_response(content, token_count):
    """Simulate an Ollama API response."""
    return SimpleNamespace(
        message=SimpleNamespace(content=content),
        eval_count=token_count,
    )


def test_ollama_agent_returns_real_response_and_tokens():
    """The agent must preserve Ollama's response and token count."""

    with patch("shrinkhala_swarm.ollama_agent.Client") as mock_client:
        mock_client.return_value.chat.return_value = fake_response(
            "Security is important in multi-agent systems.",
            42,
        )

        runner = make_ollama_runner(model="qwen2.5:3b")
        result = runner("Explain AI security.", {})

        assert isinstance(result, AgentResult)
        assert result.raw_output == (
            "Security is important in multi-agent systems."
        )
        assert result.token_count == 42

        kwargs = mock_client.return_value.chat.call_args.kwargs
        assert kwargs["model"] == "qwen2.5:3b"


def test_ollama_agent_passes_directed_context():
    """Only context provided to this agent is forwarded."""

    with patch("shrinkhala_swarm.ollama_agent.Client") as mock_client:
        mock_client.return_value.chat.return_value = fake_response(
            "Acknowledged.",
            5,
        )

        runner = make_ollama_runner()

        runner(
            "Continue the task.",
            {
                "prior_turns": [
                    {
                        "agent_id": "agent_1",
                        "raw_output": "Previous agent's findings.",
                    }
                ]
            },
        )

        kwargs = mock_client.return_value.chat.call_args.kwargs
        messages = kwargs["messages"]

        assert messages[0]["role"] == "system"
        assert messages[1]["content"] == (
            "Previous agent's findings."
        )
        assert messages[-1]["content"] == "Continue the task."


def test_ollama_agent_rejects_empty_response():
    """Empty model output must not enter the swarm."""

    with patch("shrinkhala_swarm.ollama_agent.Client") as mock_client:
        mock_client.return_value.chat.return_value = fake_response(
            "   ",
            0,
        )

        runner = make_ollama_runner()

        with pytest.raises(ValueError, match="empty response"):
            runner("Test task.", {})


def test_ollama_agent_requires_token_usage():
    """Missing token usage must be reported as an error."""

    with patch("shrinkhala_swarm.ollama_agent.Client") as mock_client:
        mock_client.return_value.chat.return_value = fake_response(
            "Valid response.",
            None,
        )

        runner = make_ollama_runner()

        with pytest.raises(ValueError, match="token usage"):
            runner("Test task.", {})
