"""Small compatibility helpers for component results."""
from collections.abc import Mapping
from typing import Any


def field(obj: Any, name: str) -> Any:
    """Read a result field from a mapping or a model instance.

    Component A exposes a Pydantic model. Mapping support also keeps tools
    compatible with a result that has already been serialized.
    """
    return obj[name] if isinstance(obj, Mapping) else getattr(obj, name)
