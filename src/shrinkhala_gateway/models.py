from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _validate_utc_timestamp(value: str) -> str:
    if not value.endswith("Z"):
        raise ValueError("timestamp must be UTC and end with 'Z'")
    try:
        datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise ValueError("timestamp must be ISO 8601") from exc
    return value


def utc_timestamp() -> str:
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


class VerificationStatus(str, Enum):
    VALID = "VALID"
    INVALID = "INVALID"


class AgentTurnEvent(BaseModel):
    session_id: str
    turn_id: int = Field(ge=0)
    agent_id: str
    recipient_agent_id: str | None
    raw_output: str
    timestamp: str
    metadata: dict[str, Any]

    @field_validator("session_id")
    @classmethod
    def validate_session_id(cls, value: str) -> str:
        parsed = UUID(value)
        if parsed.version != 4:
            raise ValueError("session_id must be a UUID4")
        return str(parsed)

    @field_validator("agent_id", "raw_output")
    @classmethod
    def validate_non_empty_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("value must not be empty")
        return value

    @field_validator("timestamp")
    @classmethod
    def validate_timestamp(cls, value: str) -> str:
        return _validate_utc_timestamp(value)

    @model_validator(mode="after")
    def validate_metadata(self) -> "AgentTurnEvent":
        required = {"model", "token_count", "latency_ms"}
        missing = required - self.metadata.keys()
        if missing:
            raise ValueError(f"metadata is missing required keys: {sorted(missing)}")
        if not isinstance(self.metadata["model"], str):
            raise ValueError("metadata.model must be a string")
        if (
            not isinstance(self.metadata["token_count"], int)
            or isinstance(self.metadata["token_count"], bool)
            or self.metadata["token_count"] < 0
        ):
            raise ValueError("metadata.token_count must be a non-negative integer")
        latency_ms = self.metadata["latency_ms"]
        if (
            not isinstance(latency_ms, (int, float))
            or isinstance(latency_ms, bool)
            or latency_ms < 0
        ):
            raise ValueError("metadata.latency_ms must be a non-negative number")
        return self


class GatewayChainRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    session_id: str
    turn_id: int = Field(ge=0)
    chain_position: int = Field(ge=0)
    computed_hash: str
    previous_hash: str
    verification_status: VerificationStatus
    forwarded: bool
    timestamp_verified: str

    @field_validator("session_id")
    @classmethod
    def validate_session_id(cls, value: str) -> str:
        parsed = UUID(value)
        if parsed.version != 4:
            raise ValueError("session_id must be a UUID4")
        return str(parsed)

    @field_validator("computed_hash")
    @classmethod
    def validate_computed_hash(cls, value: str) -> str:
        if len(value) != 64 or any(char not in "0123456789abcdef" for char in value):
            raise ValueError("computed_hash must be 64 lowercase hexadecimal characters")
        return value

    @field_validator("previous_hash")
    @classmethod
    def validate_previous_hash(cls, value: str) -> str:
        if value == "GENESIS":
            return value
        if len(value) != 64 or any(char not in "0123456789abcdef" for char in value):
            raise ValueError(
                "previous_hash must be 'GENESIS' or 64 lowercase hexadecimal characters"
            )
        return value

    @field_validator("timestamp_verified")
    @classmethod
    def validate_timestamp_verified(cls, value: str) -> str:
        return _validate_utc_timestamp(value)


class ChainTruncationResult(BaseModel):
    session_id: str
    rollback_to_turn_id: int
    removed_turn_ids: list[int]
    new_tip_hash: str
