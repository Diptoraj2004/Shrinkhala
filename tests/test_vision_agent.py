
from unittest.mock import Mock, patch

import pytest

from shrinkhala_swarm.core import AgentResult
from shrinkhala_swarm.vision_agent import make_vision_runner


@pytest.fixture
def image_file(tmp_path):
    path = tmp_path / "sample.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"test-image-data")
    return path


def fake_response(
    content="The image contains a test object.",
    tokens=42,
    finish_reason="stop",
):
    response = Mock()
    response.json.return_value = {
        "choices": [
            {
                "message": {"content": content},
                "finish_reason": finish_reason,
            }
        ],
        "usage": {"completion_tokens": tokens},
    }
    return response


def test_vision_agent_returns_response_and_tokens(image_file):
    with (
        patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-key"}),
        patch("shrinkhala_swarm.vision_agent.httpx.post") as mock_post,
    ):
        mock_post.return_value = fake_response()

        runner = make_vision_runner(str(image_file))
        result = runner("Describe this image.", {})

        assert isinstance(result, AgentResult)
        assert result.raw_output == "The image contains a test object."
        assert result.token_count == 42

        request = mock_post.call_args.kwargs["json"]
        content = request["messages"][-1]["content"]

        assert content[0]["type"] == "text"
        assert content[1]["type"] == "image_url"
        assert content[1]["image_url"]["url"].startswith(
            "data:image/png;base64,"
        )


def test_vision_agent_rejects_missing_image(tmp_path):
    with pytest.raises(FileNotFoundError):
        make_vision_runner(str(tmp_path / "missing.png"))


def test_vision_agent_rejects_unsupported_format(tmp_path):
    path = tmp_path / "sample.txt"
    path.write_text("Not an image")

    with pytest.raises(ValueError, match="Unsupported image format"):
        make_vision_runner(str(path))


def test_vision_agent_rejects_empty_image(tmp_path):
    path = tmp_path / "empty.png"
    path.write_bytes(b"")

    with pytest.raises(ValueError, match="empty"):
        make_vision_runner(str(path))


def test_vision_agent_requires_api_key(image_file):
    with patch.dict("os.environ", {}, clear=True):
        runner = make_vision_runner(str(image_file))

        with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
            runner("Describe this image.", {})


def test_vision_agent_rejects_truncated_response(image_file):
    with (
        patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-key"}),
        patch("shrinkhala_swarm.vision_agent.httpx.post") as mock_post,
    ):
        mock_post.return_value = fake_response(
            finish_reason="length"
        )

        runner = make_vision_runner(str(image_file))

        with pytest.raises(ValueError, match="truncated"):
            runner("Describe this image.", {})


def test_vision_agent_rejects_empty_response(image_file):
    with (
        patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-key"}),
        patch("shrinkhala_swarm.vision_agent.httpx.post") as mock_post,
    ):
        mock_post.return_value = fake_response(content="")

        runner = make_vision_runner(str(image_file))

        with pytest.raises(ValueError, match="empty response"):
            runner("Describe this image.", {})


def test_vision_agent_rejects_missing_token_usage(image_file):
    with (
        patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-key"}),
        patch("shrinkhala_swarm.vision_agent.httpx.post") as mock_post,
    ):
        mock_post.return_value = fake_response(tokens=None)

        runner = make_vision_runner(str(image_file))

        with pytest.raises(ValueError, match="token usage"):
            runner("Describe this image.", {})
