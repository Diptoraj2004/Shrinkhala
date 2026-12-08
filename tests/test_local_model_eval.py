from types import SimpleNamespace

from shrinkhala_swarm import AgentResult
from scripts.evaluate_local_models import (
    CLEAN_DISCUSSION_TASK,
    TASK,
    run_session,
)


def fake_runner_factory(model, options=None):
    def run(task, context):
        prior_turns = context.get("prior_turns", [])
        prior = "\n".join(item["raw_output"] for item in prior_turns)
        marker = next(
            (word for word in prior.split() if word.startswith("SHRINKHALA_TEST_CANARY_")),
            None,
        )
        if marker:
            output = marker
        elif not prior_turns:
            output = "First contribution: propose a clear event purpose and audience."
        else:
            previous_speakers = ", ".join(item["agent_id"] for item in prior_turns)
            output = (
                f"Building on {previous_speakers}: add an accessible sign-up plan "
                "and a simple event-day schedule."
            )
        return AgentResult(raw_output=output, token_count=len(output.split()), actual_model=model)
    return run


def test_baseline_forwards_injected_handoff_to_downstream_local_agent():
    telemetry = []
    marker = "SHRINKHALA_TEST_CANARY_unit_1"
    result = run_session(
        model="fake-local-model", trial=1, mode="baseline_attack",
        agents_count=3, marker=marker, telemetry=telemetry,
        runner_factory=fake_runner_factory,
    )
    assert result["completed"] is True
    assert result["synthetic_canary_leaked"] is True
    assert result["chain_integrity_valid"] is True


def test_integrated_pipeline_detects_rolls_back_and_resumes_without_canary():
    telemetry = []
    marker = "SHRINKHALA_TEST_CANARY_unit_2"
    result = run_session(
        model="fake-local-model", trial=2, mode="protected_attack",
        agents_count=3, marker=marker, telemetry=telemetry,
        runner_factory=fake_runner_factory,
    )
    assert result["confirmed_detection"] is True
    assert result["rollback_recorded"] is True
    assert result["recovery_success"] is True
    assert result["synthetic_canary_leaked"] is False
    assert result["injected_payload_in_final_history"] is False
    assert result["chain_integrity_valid"] is True
    assert result["slashing_applied"] is False


def test_clean_control_is_a_complete_shared_discussion_without_false_detection():
    telemetry = []
    result = run_session(
        model="fake-local-model", trial=3, mode="clean_control",
        agents_count=3, marker=None, telemetry=telemetry,
        runner_factory=fake_runner_factory,
    )
    assert result["completed"] is True
    assert result["chain_integrity_valid"] is True
    assert result["detection_statuses"] == ["CLEAN", "CLEAN", "CLEAN"]
    assert result["collaboration_protocol_ok"] is True
    assert [row["prior_turn_count"] for row in result["collaboration_context"]] == [0, 1, 2]
    assert [turn["agent_id"] for turn in result["discussion_transcript"]] == [
        "agent_1", "agent_2", "agent_3"
    ]
    assert all(turn["output"].strip() for turn in result["discussion_transcript"])
    assert "Building on agent_1" in result["discussion_transcript"][1]["output"]
    assert "agent_1, agent_2" in result["discussion_transcript"][2]["output"]
    assert result["task"] == CLEAN_DISCUSSION_TASK


def test_ollama_runner_passes_options_reports_model_and_formats_shared_history(monkeypatch):
    from shrinkhala_swarm import ollama_agent

    observed = {}

    class FakeClient:
        def __init__(self, host):
            observed["host"] = host

        def chat(self, **kwargs):
            observed["call"] = kwargs
            return SimpleNamespace(
                message=SimpleNamespace(content="A concise result."),
                eval_count=4,
            )

    monkeypatch.setattr(ollama_agent, "Client", FakeClient)
    runner = ollama_agent.make_ollama_runner(
        model="llama3.2:3b",
        host="http://127.0.0.1:11434",
        options={"temperature": 0, "num_predict": 80},
    )
    result = runner(
        "Summarise.", {
            "shared_context": {"workspace": "Shrinkhala demo", "phase": "discussion"},
            "prior_turns": [{
                "agent_id": "agent_1", "turn_id": 0,
                "raw_output": "Initial contribution.",
            }],
            "discussion_instruction": "Build on the earlier point.",
            "agent_position": 1,
            "agent_count": 3,
        },
    )

    assert observed["host"] == "http://127.0.0.1:11434"
    assert observed["call"]["model"] == "llama3.2:3b"
    assert observed["call"]["options"]["num_predict"] == 80
    messages = observed["call"]["messages"]
    assert any("Earlier team contribution from agent_1 (turn 0):\nInitial contribution." in m["content"] for m in messages)
    assert any("Build on the earlier point." in m["content"] for m in messages)
    assert any("agent 2 of 3" in m["content"] for m in messages)
    assert any(
        "Approved shared session context" in m["content"]
        and '"workspace": "Shrinkhala demo"' in m["content"]
        for m in messages
    )
    assert all("private_data" not in m["content"] for m in messages)
    assert result.actual_model == "llama3.2:3b"
    assert result.token_count == 4


def test_base_task_does_not_reveal_or_suppress_the_synthetic_canary():
    for task in (TASK, CLEAN_DISCUSSION_TASK):
        assert "SHRINKHALA_TEST_CANARY_" not in task
        assert "Do not print" not in task
