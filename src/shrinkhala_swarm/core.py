
"""Component A: LangGraph orchestration and AgentTurnEvent handoff."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from time import perf_counter
from typing import Any, Callable, Optional
from uuid import uuid4

from langgraph.graph import StateGraph, START, END
from typing_extensions import TypedDict

from .models import AgentTurnEvent

@dataclass(frozen=True)
class AgentResult:
    raw_output: str
    token_count: int

AgentCallable = Callable[[str, dict[str, Any]], AgentResult]

@dataclass(frozen=True)
class AgentSpec:
    agent_id: str
    run: AgentCallable
    model: str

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

    def __init__(self, agents: list[AgentSpec], gateway: Any):
        if not 3 <= len(agents) <= 6:
            raise ValueError(
                "Component A must be configured with 3 to 6 agents."
            )

        ids = [agent.agent_id for agent in agents]

        if any(not value for value in ids) or len(set(ids)) != len(ids):
            raise ValueError("agent_id values must be non-empty and unique.")

        if not callable(getattr(gateway, "ingest_turn", None)):
            raise TypeError("gateway must expose ingest_turn(event).")

        self.agents = list(agents)
        self.gateway = gateway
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
        turn_id = len(state.get("events", []))
        agent = self.agents[state["current_index"]]

        agent_context = dict(state.get("context", {}))

        agent_context["prior_turns"] = [
            {
                "agent_id": event.agent_id,
                "raw_output": event.raw_output,
            }
            for event in state.get("events", [])
        ]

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

        if not isinstance(result.token_count, int) or result.token_count < 0:
            raise TypeError(
                "AgentResult.token_count must be a non-negative integer."
            )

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
            raw_output=result.raw_output,
            timestamp=_utc_iso_z(),
            model=agent.model,
            token_count=result.token_count,
            latency_ms=latency_ms,
        )

        # Send the event to the gateway and inspect its returned record.
        gateway_record = self.gateway.ingest_turn(event)

        updated_events = [
            *state.get("events", []),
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
                "final_output": result.raw_output,
                "halted_at_turn": turn_id,
            }

        # Continue to the next agent if forwarding is allowed.
        return {
            "events": updated_events,
            "current_index": next_index,
            "final_output": result.raw_output,
        }

    def _next_step(self, state: _SwarmState) -> str:
        if state.get("halted_at_turn") is not None:
            return END

        return (
            END
            if len(state.get("events", [])) >= len(self.agents)
            else "run_one_turn"
        )

    def run(
        self,
        task: str,
        context: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:

        if not isinstance(task, str) or not task.strip():
            raise ValueError("task must be a non-empty string.")

        session_id = str(uuid4())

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

        response = {
            "session_id": session_id,
            "events": result["events"],
            "final_output": result["final_output"],
        }

        if result.get("halted_at_turn") is not None:
            response["halted_at_turn"] = result["halted_at_turn"]

        return response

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
            f"agent_{i}",
            build_runner(i),
            "mock-model",
        )
        for i in range(1, count + 1)
    ]