from datetime import datetime, timezone
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, field_validator

SourceComponent = Literal["A", "B", "C", "D"]
EntryType = Literal[
    "AGENT_TURN",
    "HASH_VERIFIED",
    "DETECTION",
    "HEALING_DIRECTIVE",
    "CHAIN_EVENT",
    "CHAIN_TRUNCATION",
]


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace(
        "+00:00", "Z"
    )


class AuditTrailEntry(BaseModel):
    entry_id: str = Field(default_factory=lambda: str(uuid4()))
    seq: int | None = None  # arrival number, assigned by the database
    session_id: str | None = None
    turn_id: int | None = None
    source_component: SourceComponent
    entry_type: EntryType
    summary: str
    full_payload: dict[str, Any]
    detection_status: str | None = None
    timestamp: str

    @field_validator("entry_id")
    @classmethod
    def validate_entry_id(cls, value: str) -> str:
        parsed = UUID(value)
        if parsed.version != 4:
            raise ValueError("entry_id must be a UUID4")
        return str(parsed)

    @field_validator("session_id")
    @classmethod
    def validate_session_id(cls, value: str | None) -> str | None:
        return None if value is None else str(UUID(value))

    @field_validator("summary")
    @classmethod
    def validate_summary(cls, value: str) -> str:
        summary = " ".join(value.split())
        if not summary:
            raise ValueError("summary must not be empty")
        return summary

    @field_validator("timestamp")
    @classmethod
    def normalize_timestamp(cls, value: str) -> str:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("timestamp must be ISO 8601") from exc
        if parsed.tzinfo is None:
            raise ValueError("timestamp must include a timezone")
        return parsed.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace(
            "+00:00", "Z"
        )


class AgentCardAttestation(BaseModel):
    agent_id: str
    agent_card_hash: str
    agent_address: str
    registered_at: str
    card_fields_hashed: list[str]


class SessionSummary(BaseModel):
    session_id: str
    first_timestamp: str
    last_timestamp: str
    entry_count: int
    has_injection: bool
