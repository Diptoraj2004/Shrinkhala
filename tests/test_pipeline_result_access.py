from pydantic import BaseModel

from shrinkhala_pipeline.result_access import field


class ResultModel(BaseModel):
    session_id: str
    events: list[str]


def test_field_reads_values_from_a_pydantic_result():
    result = ResultModel(session_id="session-1", events=["turn-0"])

    assert field(result, "session_id") == "session-1"
    assert field(result, "events") == ["turn-0"]


def test_field_reads_values_from_a_mapping():
    result = {"session_id": "session-2", "events": ["turn-1"]}

    assert field(result, "session_id") == "session-2"
    assert field(result, "events") == ["turn-1"]


def test_field_keeps_missing_values_explicit():
    result = ResultModel(session_id="session-3", events=[])

    try:
        field(result, "missing")
    except AttributeError:
        pass
    else:
        raise AssertionError("missing model fields should raise AttributeError")

    try:
        field({}, "missing")
    except KeyError:
        pass
    else:
        raise AssertionError("missing mapping fields should raise KeyError")
