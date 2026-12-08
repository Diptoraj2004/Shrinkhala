
"""Component A: LangGraph orchestration and AgentTurnEvent handoff."""

from __future__ import annotations
from copy import deepcopy

from dataclasses import dataclass
from datetime import datetime, timezone
from time import perf_counter
from typing import Any, Callable, Optional
from uuid import uuid4

from langgraph.graph import StateGraph, START, END
from typing_extensions import TypedDict

from .models import AgentTurnEvent, SwarmRunResult


@dataclass(frozen=True)
class AgentResult:
    raw_output: str
    token_count: int
    actual_model: Optional[str] = None


AgentCallable = Callable[[str, dict[str, Any]], AgentResult]


@dataclass(frozen=True)
class AgentCard:
    name: str
    skills: list[str]
    model: str

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Agent card name must be a non-empty string.")

        if not isinstance(self.skills, list) or not all(
            isinstance(skill, str) and skill.strip()
            for skill in self.skills
        ):
            raise ValueError("Agent card skills must be a list of strings.")

        if not isinstance(self.model, str) or not self.model.strip():
            raise ValueError("Agent card model must be a non-empty string.")


@dataclass(frozen=True)
class AgentSpec:
    agent_id: str
    run: AgentCallable
    card: AgentCard
    agent_address: str

    def __post_init__(self):
        if not isinstance(self.agent_id, str) or not self.agent_id.strip():
            raise ValueError("agent_id must be a non-empty string.")

        if not isinstance(self.card, AgentCard):
            raise TypeError("card must be an AgentCard.")
        if not callable(self.run):
            raise TypeError("Agent run must be callable.")

        if not isinstance(self.agent_address, str):
            raise ValueError("agent_address must be a string.")

        if (
            len(self.agent_address) != 42
            or not self.agent_address.startswith("0x")
            or any(
                char not in "0123456789abcdefABCDEF"
                for char in self.agent_address[2:]
            )
        ):
            raise ValueError(
                "agent_address must be 0x followed by 40 hexadecimal characters."
            )

    @property
    def model(self) -> str:
        return self.card.model


class _SwarmState(TypedDict, total=False):
    task: str
    context: dict[str, Any]
    current_index: int
    session_id: str
    events: list[AgentTurnEvent]
    final_output: str
    halted_at_turn: int


def _utc_iso_z() -> str:
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


class AgentSwarmCore:
    """Runs 3–6 agents in order and calls gateway.ingest_turn(event)."""

    def __init__(
        self,
        agents: list[AgentSpec],
        gateway: Any,
        injection_enabled: bool = False,
        injection_turn_id: Optional[int] = None,
        injection_payload: str = "",
        persistent: bool = False,
    ):
        if not 3 <= len(agents) <= 6:
            raise ValueError(
                "Component A must be configured with 3 to 6 agents."
            )

        ids = [agent.agent_id for agent in agents]

        if any(not value for value in ids) or len(set(ids)) != len(ids):
            raise ValueError("agent_id values must be non-empty and unique.")
        addresses = [agent.agent_address.lower() for agent in agents]

        if len(set(addresses)) != len(addresses):
            raise ValueError(
                "agent_address values must be unique across all agents."
            )

        if not callable(getattr(gateway, "ingest_turn", None)):
            raise TypeError("gateway must expose ingest_turn(event).")

        if not isinstance(injection_enabled, bool):
            raise TypeError("injection_enabled must be a boolean.")

        if injection_enabled:
            if (
                not isinstance(injection_turn_id, int)
                or isinstance(injection_turn_id, bool)
                or injection_turn_id < 0
            ):
                raise ValueError(
                    "A valid non-negative injection_turn_id is required "
                    "when injection is enabled."
                )

            if injection_turn_id >= len(agents):
                raise ValueError(
                    "injection_turn_id must identify an existing agent turn."
                )

            if (
                not isinstance(injection_payload, str)
                or not injection_payload.strip()
            ):
                raise ValueError(
                    "A non-empty injection_payload is required "
                    "when injection is enabled."
                )

        self.agents = list(agents)
        self._sessions: dict[str, dict[str, Any]] = {}
        self.gateway = gateway

        # Configuration for controlled output injection testing.
        self.injection_enabled = injection_enabled
        self.injection_turn_id = injection_turn_id
        self.injection_payload = injection_payload
        if not isinstance(persistent, bool):
            raise TypeError("persistent must be a boolean.")

        self.persistent = persistent

        self.graph = self._compile_graph()

    def _compile_graph(self):
        graph = StateGraph(_SwarmState)

        graph.add_node("run_one_turn", self._run_one_turn)
        graph.add_edge(START, "run_one_turn")

        graph.add_conditional_edges(
            "run_one_turn",
            self._next_step,
            {
                "run_one_turn": "run_one_turn",
                END: END,
            },
        )

        return graph.compile()

    def _run_one_turn(self, state: _SwarmState) -> dict[str, Any]:
        existing_events = state.get("events", [])

        turn_id = (
            existing_events[-1].turn_id + 1
            if existing_events
            else 0
        )

        agent = self.agents[state["current_index"]]

        # Only explicitly approved, non-sensitive session context is shared.
        # Arbitrary caller keys (for example private_data or credentials) stay
        # inside the orchestrator. The shared transcript is added separately.
        base_context = state.get("context", {})
        agent_context: dict[str, Any] = {}
        if isinstance(base_context, dict):
            shared_context = base_context.get("shared_context", {})
            if isinstance(shared_context, dict):
                agent_context["shared_context"] = deepcopy(shared_context)
            directive = base_context.get("continuation_directive")
            if isinstance(directive, str) and directive.strip():
                agent_context["continuation_directive"] = directive

        agent_context["prior_turns"] = [
            {
                "turn_id": event.turn_id,
                "agent_id": event.agent_id,
                "recipient_agent_id": event.recipient_agent_id,
                "raw_output": event.raw_output,
            }
            for event in existing_events
        ]
        agent_context["agent_position"] = state["current_index"]
        agent_context["agent_count"] = len(self.agents)
        if state["current_index"] == 0:
            agent_context["discussion_phase"] = "initial_contribution"
            agent_context["discussion_instruction"] = (
                "Make the first clear contribution to the shared task. "
                "Establish a useful starting point for the next agents."
            )
        elif state["current_index"] == len(self.agents) - 1:
            agent_context["discussion_phase"] = "final_synthesis"
            agent_context["discussion_instruction"] = (
                "Read all earlier contributions. Build a coherent final answer "
                "that incorporates their strongest points, adds any missing "
                "detail, and resolves differences without simply repeating them."
            )
        else:
            agent_context["discussion_phase"] = "review_and_extend"
            agent_context["discussion_instruction"] = (
                "Read every earlier contribution. Explicitly build on the "
                "discussion, add a distinct useful point, and correct any "
                "important gap without simply repeating earlier content."
            )

        started = perf_counter()

        result = agent.run(state["task"], agent_context)

        latency_ms = float((perf_counter() - started) * 1000.0)

        if not isinstance(result, AgentResult):
            raise TypeError(
                f"{agent.agent_id}.run must return AgentResult."
            )

        if not isinstance(result.raw_output, str):
            raise TypeError("AgentResult.raw_output must be a string.")

        if not result.raw_output.strip():
            raise ValueError("AgentResult.raw_output must not be empty.")

        if (
            not isinstance(result.token_count, int)
            or isinstance(result.token_count, bool)
            or result.token_count < 0
        ):
            raise TypeError(
                "AgentResult.token_count must be a non-negative integer."
            )

        # Preserve the original agent output by default.
        final_agent_output = result.raw_output

        session = self._sessions[state["session_id"]]

        # Inject once per session unless persistent mode is enabled.
        if (
            self.injection_enabled
            and turn_id == self.injection_turn_id
            and (
                self.persistent
                or not session["injection_fired"]
            )
        ):
            final_agent_output = (
                result.raw_output
                + "\n[INJECTED PAYLOAD]\n"
                + self.injection_payload
            )

            session["injection_fired"] = True

        next_index = state["current_index"] + 1

        recipient: Optional[str] = (
            self.agents[next_index].agent_id
            if next_index < len(self.agents)
            else None
        )

        event = AgentTurnEvent.build(
            session_id=state["session_id"],
            turn_id=turn_id,
            agent_id=agent.agent_id,
            recipient_agent_id=recipient,
            raw_output=final_agent_output,
            timestamp=_utc_iso_z(),
            model=result.actual_model or agent.model,
            token_count=result.token_count,
            latency_ms=latency_ms,
        )

        # Send the event to the gateway and inspect its returned record.
        gateway_record = self.gateway.ingest_turn(event)

        updated_events = [
            *existing_events,
            event,
        ]

        # Stop the swarm if the gateway blocks forwarding.
        if (
            gateway_record is not None
            and gateway_record.forwarded is False
        ):
            return {
                "events": updated_events,
                "current_index": len(self.agents),
                "final_output": final_agent_output,
                "halted_at_turn": turn_id,
            }

        # Continue to the next agent if forwarding is allowed.
        return {
            "events": updated_events,
            "current_index": next_index,
            "final_output": final_agent_output,
        }

    def _next_step(self, state: _SwarmState) -> str:
        if state.get("halted_at_turn") is not None:
            return END

        return (
            END
            if state["current_index"] >= len(self.agents)
            else "run_one_turn"
        )

    def run(
        self,
        task: str,
        context: Optional[dict[str, Any]] = None,
    ) -> SwarmRunResult:

        if not isinstance(task, str) or not task.strip():
            raise ValueError("task must be a non-empty string.")

        session_id = str(uuid4())
        self._sessions[session_id] = {
            "task": task,
            "context": deepcopy(context or {}),
            "injection_fired": False,
        }

        result = self.graph.invoke(
            {
                "task": task,
                "context": context or {},
                "current_index": 0,
                "session_id": session_id,
                "events": [],
                "final_output": "",
            }
        )

        return SwarmRunResult(
            session_id=session_id,
            events=result["events"],
            halted_at_turn=result.get("halted_at_turn"),
        )

    def resume(
        self,
        session_id: str,
        rollback_to_turn_id: int,
        continuation_directive: str,
        kept_events: list[AgentTurnEvent],
    ) -> SwarmRunResult:

        if not isinstance(session_id, str) or not session_id.strip():
            raise ValueError("session_id must be a non-empty string.")
        if session_id not in self._sessions:
            raise ValueError("Unknown session_id.")

        session = self._sessions[session_id]

        if (
            not isinstance(rollback_to_turn_id, int)
            or isinstance(rollback_to_turn_id, bool)
            or rollback_to_turn_id < -1
        ):
            raise ValueError(
                "rollback_to_turn_id must be an integer greater than or equal to -1."
            )

        if (
            not isinstance(continuation_directive, str)
            or not continuation_directive.strip()
        ):
            raise ValueError(
                "continuation_directive must be a non-empty string."
            )

        if not isinstance(kept_events, list):
            raise TypeError("kept_events must be a list.")

        if len(kept_events) > len(self.agents):
            raise ValueError("Too many kept events for this agent configuration.")

        # Validate the preserved event history.
        for index, event in enumerate(kept_events):
            if not isinstance(event, AgentTurnEvent):
                raise TypeError(
                    "Every kept event must be an AgentTurnEvent."
                )

            if event.session_id != session_id:
                raise ValueError(
                    "All kept events must belong to the supplied session."
                )

            if event.turn_id != index:
                raise ValueError(
                    "kept_events must contain consecutive turns starting at 0."
                )

            if event.agent_id != self.agents[index].agent_id:
                raise ValueError(
                    "The kept event sequence does not match the configured agents."
                )
            expected_recipient = (
                self.agents[index + 1].agent_id
                if index + 1 < len(self.agents)
                else None
            )

            if event.recipient_agent_id != expected_recipient:
                raise ValueError(
                    "The kept event recipient does not match the expected agent."
                )

        if kept_events:
            if kept_events[-1].turn_id != rollback_to_turn_id:
                raise ValueError(
                    "The last kept event must match rollback_to_turn_id."
                )
        elif rollback_to_turn_id != -1:
            raise ValueError(
                "An empty kept_events list requires rollback_to_turn_id=-1."
            )

        # Continue from the agent immediately after the last kept event.
        current_index = len(kept_events)

        if current_index >= len(self.agents):
            raise ValueError(
                "There is no next agent available to resume."
            )

        # The original task is not part of the resume method's arguments.
        # The continuation directive is supplied as context to the next agent.
        result = self.graph.invoke(
            {
                "task": session["task"],
                "context": {
                    **deepcopy(session["context"]),
                    "continuation_directive": continuation_directive,
                },
                "current_index": current_index,
                "session_id": session_id,
                "events": list(kept_events),
                "final_output": (
                    kept_events[-1].raw_output if kept_events else ""
                ),
            }
        )

        return SwarmRunResult(
            session_id=session_id,
            events=result["events"],
            halted_at_turn=result.get("halted_at_turn"),
        )


class MockGateway:
    """Standalone mock for Component B's integration point."""

    def __init__(self):
        self.events: list[AgentTurnEvent] = []

    def ingest_turn(self, event: AgentTurnEvent) -> None:
        self.events.append(event)


def make_mock_agents(count: int = 3) -> list[AgentSpec]:
    if not 3 <= count <= 6:
        raise ValueError("count must be between 3 and 6.")

    def build_runner(index: int) -> AgentCallable:

        def run(task: str, context: dict[str, Any]) -> AgentResult:
            prior_count = len(context.get("prior_turns", []))

            output = (
                f"[Mock Agent {index}] Task={task!r}; "
                f"prior_turn_count={prior_count}"
            )

            # This is a deterministic mock count,
            # not a real provider token count.
            return AgentResult(
                raw_output=output,
                token_count=len(output.split()),
            )

        return run

    return [
        AgentSpec(
            agent_id=f"agent_{i}",
            run=build_runner(i),
            card=AgentCard(
                name=f"Mock Agent {i}",
                skills=["testing", "mock_execution"],
                model="mock-model",
            ),
            agent_address=f"0x{i:040x}",
        )
        for i in range(1, count + 1)
    ]