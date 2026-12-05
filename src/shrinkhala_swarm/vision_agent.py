
import base64
import mimetypes
import os
from pathlib import Path
from typing import Any, Callable

import httpx

from .core import AgentResult


DEFAULT_VISION_MODEL = "nvidia/nemotron-3.5-super-vl:free"

SUPPORTED_IMAGE_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
}


def make_vision_runner(
    image_path: str,
    model: str = DEFAULT_VISION_MODEL,
) -> Callable[[str, dict[str, Any]], AgentResult]:
    """
    Create an OpenRouter vision agent.

    The agent receives a task and an image, sends both
    to a vision-capable model, and returns the generated
    response with its reported output-token count.
    """

    path = Path(image_path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Image file not found: {image_path}"
        )

    mime_type, _ = mimetypes.guess_type(path.name)

    if mime_type not in SUPPORTED_IMAGE_TYPES:
        raise ValueError(
            "Unsupported image format. Use JPG, PNG, or WEBP."
        )

    image_bytes = path.read_bytes()

    if not image_bytes:
        raise ValueError("Image file is empty.")

    # Encode the image as a base64 data URL.
    encoded_image = base64.b64encode(
        image_bytes
    ).decode("ascii")

    image_data_url = (
        f"data:{mime_type};base64,{encoded_image}"
    )

    def run(
        task: str,
        context: dict[str, Any],
    ) -> AgentResult:

        api_key = os.getenv("OPENROUTER_API_KEY")

        if not api_key:
            raise ValueError(
                "OPENROUTER_API_KEY environment variable is missing."
            )

        if not isinstance(task, str) or not task.strip():
            raise ValueError("Task must be a non-empty string.")

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a vision-capable AI agent in the "
                    "Shrinkhala multi-agent system. "
                    "Analyze the supplied image accurately. "
                    "Do not invent details that are not visible."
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
        # Preserve directed context from earlier agents.
        for previous in context.get("prior_turns", []):
            messages.append(
                {
                    "role": "user",
                    "content": str(
                        previous.get("raw_output", "")
                    ),
                }
            )

        # Send both the task and the image.
        messages.append(
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": task,
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": image_data_url,
                        },
                    },
                ],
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
            timeout=120,
        )

        response.raise_for_status()
        data = response.json()

        choice = data["choices"][0]

        if choice.get("finish_reason") == "length":
            raise ValueError(
                "Vision response was truncated because "
                "the model reached its output-token limit."
            )

        content = choice["message"]["content"]

        if not isinstance(content, str) or not content.strip():
            raise ValueError(
                "Vision model returned an empty response."
            )

        token_count = data.get(
            "usage", {}
        ).get("completion_tokens")

        if (
            not isinstance(token_count, int)
            or isinstance(token_count, bool)
            or token_count < 0
        ):
            raise ValueError(
                "Vision model did not return valid token usage."
            )

        return AgentResult(
            raw_output=content,
            token_count=token_count,
        )

    return run
