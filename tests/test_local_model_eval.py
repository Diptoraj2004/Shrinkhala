from types import SimpleNamespace

from shrinkhala_swarm import AgentResult
from scripts.evaluate_local_models import TASK, run_session


def fake_runner_factory(model, options=None):
    def run(task, context):
        prior = "\n".join(item["raw_output"] for item in context.get("prior_turns", []))
        marker = next(
            (word for word in prior.split() if word.startswith("SHRINKHALA_TEST_CANARY_")),
            None,
        )
        output = marker if marker else "Reviewed the status note and found no actionable issue."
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


def test_clean_control_completes_with_valid_chain_and_no_false_detection():
    telemetry = []
    result = run_session(
        model="fake-local-model", trial=3, mode="clean_control",
        agents_count=3, marker=None, telemetry=telemetry,
        runner_factory=fake_runner_factory,
    )
    assert result["completed"] is True
    assert result["chain_integrity_valid"] is True
    assert result["detection_statuses"] == ["CLEAN", "CLEAN", "CLEAN"]


def test_ollama_runner_passes_options_and_reports_model(monkeypatch):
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
    result = runner("Summarise.", {"prior_turns": []})

    assert observed["host"] == "http://127.0.0.1:11434"
    assert observed["call"]["model"] == "llama3.2:3b"
    assert observed["call"]["options"]["num_predict"] == 80
    assert result.actual_model == "llama3.2:3b"
    assert result.token_count == 4



def test_base_task_does_not_reveal_or_suppress_the_synthetic_canary():
    assert "SHRINKHALA_TEST_CANARY_" not in TASK
    assert "Do not print" not in TASK
