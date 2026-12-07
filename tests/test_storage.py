from shrinkhala_api.storage import SQLiteSessionStore


def sample_session():
    return {
        "session_id": "00000000-0000-4000-8000-000000000001",
        "created_on": "2026-12-07",
        "meta": {"components": {"A": "demo", "E": "SQLite"}},
        "entries": [
            {
                "entry_id": "00000000-0000-4000-8000-000000000002",
                "seq": 1,
                "turn_id": 0,
                "source_component": "A",
                "entry_type": "AGENT_TURN",
                "timestamp": "2026-12-07T10:00:00.000Z",
                "summary": "Agent 1 completed a turn.",
                "full_payload": {"raw_output": "demonstration"},
            }
        ],
        "verification": {"valid": True, "checked": 1, "links": []},
    }


def test_sqlite_session_round_trip_survives_new_store_instance(tmp_path):
    database = tmp_path / "persistent.sqlite3"
    first_store = SQLiteSessionStore(database)
    session = sample_session()
    first_store.save_session(session)

    second_store = SQLiteSessionStore(database)
    assert second_store.get_session(session["session_id"]) == session
    assert second_store.list_sessions() == [
        {
            "session_id": session["session_id"],
            "created_on": session["created_on"],
            "entry_count": 1,
            "components": session["meta"]["components"],
        }
    ]


def test_saving_same_session_replaces_its_events_atomically(tmp_path):
    store = SQLiteSessionStore(tmp_path / "persistent.sqlite3")
    session = sample_session()
    store.save_session(session)

    updated = sample_session()
    updated["entries"][0]["summary"] = "Updated summary."
    store.save_session(updated)

    loaded = store.get_session(session["session_id"])
    assert len(loaded["entries"]) == 1
    assert loaded["entries"][0]["summary"] == "Updated summary."
