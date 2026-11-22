
from unittest.mock import patch

import pytest

from shrinkhala_swarm.model_provider import make_model_runner


def test_default_provider_is_ollama():
    """Ollama must be the default provider."""

    with patch(
        "shrinkhala_swarm.model_provider.make_ollama_runner"
    ) as mock_runner:
        runner = make_model_runner()

        mock_runner.assert_called_once_with(model="qwen2.5:3b")
        assert runner is mock_runner.return_value


def test_custom_ollama_model():
    """Allow selection of another local Ollama model."""

    with patch(
        "shrinkhala_swarm.model_provider.make_ollama_runner"
    ) as mock_runner:
        runner = make_model_runner(
            provider="ollama",
            model="llama3.2:3b",
        )

        mock_runner.assert_called_once_with(model="llama3.2:3b")
        assert runner is mock_runner.return_value


def test_provider_name_is_case_insensitive():
    """Provider names should not depend on capitalization."""

    with patch(
        "shrinkhala_swarm.model_provider.make_ollama_runner"
    ) as mock_runner:
        make_model_runner(provider=" OLLAMA ")

        mock_runner.assert_called_once_with(model="qwen2.5:3b")


def test_huggingface_not_implemented():
    """Hugging Face must not falsely appear supported."""

    with pytest.raises(NotImplementedError, match="Hugging Face"):
        make_model_runner(provider="huggingface")



def test_openrouter_provider_selection():
    """OpenRouter must return the configured API runner."""

    with patch(
        "shrinkhala_swarm.model_provider.make_openrouter_runner"
    ) as mock_runner:
        runner = make_model_runner(
            provider="openrouter",
            model="test-model:free",
        )

        mock_runner.assert_called_once_with(
            model="test-model:free"
        )
        assert runner is mock_runner.return_value



def test_unknown_provider_is_rejected():
    """Unknown providers must produce a clear error."""

    with pytest.raises(ValueError, match="Unsupported model provider"):
        make_model_runner(provider="unknown_provider")
