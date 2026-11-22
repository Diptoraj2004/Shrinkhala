
"""Tests for Shrinkhala's OpenRouter agent."""

from unittest.mock import patch

import httpx
import pytest

from shrinkhala_swarm.core import AgentResult
from shrinkhala_swarm.openrouter_agent import make_openrouter_runner


def fake_response(
    content="Security is important.",
    tokens=25,
    status_code=200,
):
    """Simulate an OpenRouter HTTP response."""

    request = httpx.Request(
        "POST",
        "https://openrouter.ai/api/v1/chat/completions",
    )

    return httpx.Response(
        status_code,
        request=request,
        json={
            "choices": [
                {"message": {"content": content}}
            ],
            "usage": {
                "completion_tokens": tokens,
            },
        },
    )


def test_openrouter_returns_response_and_tokens():
    """Preserve provider output and actual reported token count."""

    with (
        patch.dict(
            "os.environ",
            {"OPENROUTER_API_KEY": "test-secret"},
        ),
        patch(
            "shrinkhala_swarm.openrouter_agent.httpx.post"
        ) as mock_post,
    ):
        mock_post.return_value = fake_response(
            content="Agents need security.",
            tokens=42,
        )

        runner = make_openrouter_runner(
            model="test-model:free"
        )

        result = runner("Explain AI security.", {})

        assert isinstance(result, AgentResult)
        assert result.raw_output == "Agents need security."
        assert result.token_count == 42

        kwargs = mock_post.call_args.kwargs

        assert kwargs["json"]["model"] == "test-model:free"
        assert kwargs["json"]["stream"] is False
        assert kwargs["json"]["max_tokens"] == 512


def test_openrouter_passes_directed_context():
    """Pass only the context provided to the agent."""

    with (
        patch.dict(
            "os.environ",
            {"OPENROUTER_API_KEY": "test-secret"},
        ),
        patch(
            "shrinkhala_swarm.openrouter_agent.httpx.post"
        ) as mock_post,
    ):
        mock_post.return_value = fake_response()

        runner = make_openrouter_runner(
            model="test-model:free"
        )

        runner(
            "Continue the task.",
            {
                "prior_turns": [
                    {
                        "agent_id": "agent_1",
                        "raw_output": "Previous findings.",
                    }
                ]
            },
        )

        messages = mock_post.call_args.kwargs[
            "json"
        ]["messages"]

        assert messages[0]["role"] == "system"
        assert messages[1]["content"] == "Previous findings."
        assert messages[-1]["content"] == "Continue the task."


def test_openrouter_requires_api_key():
    """Missing credentials must raise a clear error."""

    with patch.dict("os.environ", {}, clear=True):
        runner = make_openrouter_runner(
            model="test-model:free"
        )

        with pytest.raises(
            ValueError,
            match="OPENROUTER_API_KEY",
        ):
            runner("Test task.", {})


def test_openrouter_rejects_empty_response():
    """Blank model output must not enter the swarm."""

    with (
        patch.dict(
            "os.environ",
            {"OPENROUTER_API_KEY": "test-secret"},
        ),
        patch(
            "shrinkhala_swarm.openrouter_agent.httpx.post"
        ) as mock_post,
    ):
        mock_post.return_value = fake_response(
            content="   "
        )

        runner = make_openrouter_runner(
            model="test-model:free"
        )

        with pytest.raises(
            ValueError,
            match="empty response",
        ):
            runner("Test task.", {})


def test_openrouter_rejects_missing_token_usage():
    """Missing usage information must be rejected."""

    with (
        patch.dict(
            "os.environ",
            {"OPENROUTER_API_KEY": "test-secret"},
        ),
        patch(
            "shrinkhala_swarm.openrouter_agent.httpx.post"
        ) as mock_post,
    ):
        mock_post.return_value = fake_response(
            tokens=None
        )

        runner = make_openrouter_runner(
            model="test-model:free"
        )

        with pytest.raises(
            ValueError,
            match="token usage",
        ):
            runner("Test task.", {})


def test_openrouter_propagates_api_errors():
    """HTTP failures must not be treated as successful responses."""

    with (
        patch.dict(
            "os.environ",
            {"OPENROUTER_API_KEY": "test-secret"},
        ),
        patch(
            "shrinkhala_swarm.openrouter_agent.httpx.post"
        ) as mock_post,
    ):
        mock_post.return_value = fake_response(
            status_code=429
        )

        runner = make_openrouter_runner(
            model="test-model:free"
        )

        with pytest.raises(httpx.HTTPStatusError):
            runner("Test task.", {})
        
def test_openrouter_rejects_truncated_response():
    """Reject AI responses that hit the output-token limit."""
    from unittest.mock import patch, Mock
    import pytest

    from shrinkhala_swarm.openrouter_agent import make_openrouter_runner

    mock_response = Mock()
    mock_response.raise_for_status.return_value = None
    mock_response.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": "This response is incomplete..."
                },
                "finish_reason": "length",
            }
        ],
        "usage": {
            "completion_tokens": 512
        },
    }

    with (
        patch.dict(
            "os.environ",
            {"OPENROUTER_API_KEY": "test-secret"},
        ),
        patch(
            "shrinkhala_swarm.openrouter_agent.httpx.post",
            return_value=mock_response,
        ),
    ):
        runner = make_openrouter_runner(
            model="test-model:free"
        )

        with pytest.raises(ValueError, match="truncated"):
            runner("Explain multi-agent systems.", {})

