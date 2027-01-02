"""Web-runtime tests: the Save gate, profile sanitisation and the
HTTP layer's malformed-request handling.

These cover webrun.py / app.py behaviour that the engine suite
(test_calculators.py) cannot see — the regressions the round-3
audit found (non-finite profile values bricking /api/meta, every
ephemeral run rewriting the state file, history coalescing eating
deliberate saves) all lived here.
"""

import io
import json
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import webrun  # noqa: E402


def make_state(data=None):
    """A State with an in-memory dict and a save() that only counts
    calls — the real state file is never touched."""
    state = webrun.State.__new__(webrun.State)
    state.lock = threading.RLock()
    state.data = dict(data or {})
    state.save_calls = 0

    def counting_save():
        state.save_calls += 1

    state.save = counting_save
    return state


# -- profile sanitisation ------------------------------------------------

def test_profile_rejects_non_finite_numbers():
    state = make_state()
    clean = state.set_profile({
        "Sex": "Male",
        "Weight (kg)": "inf",
        "Height (cm)": "1e400",
        "Age": "nan",
    })
    assert clean == {"Sex": "Male"}
    # and what lands in the state dict is strict-JSON safe
    json.dumps(state.data, allow_nan=False)


def test_profile_keeps_valid_numbers():
    state = make_state()
    clean = state.set_profile({
        "Sex": "Female", "Weight (kg)": "80.5",
        "Height (cm)": 172, "Age": "21",
    })
    assert clean == {"Sex": "Female", "Weight (kg)": 80.5,
                     "Height (cm)": 172.0, "Age": 21.0}


# -- the Save gate --------------------------------------------------------

def test_ephemeral_run_writes_nothing():
    state = make_state({"inputs": {}, "history": []})
    state.persist_run("Body", "BMI", "Body:BMI", {"x": "1"}, None,
                      log=False, save_inputs=False)
    assert state.save_calls == 0
    assert state.data == {"inputs": {}, "history": []}


def test_save_run_persists_inputs_and_history():
    state = make_state({"inputs": {}, "history": []})
    state.persist_run("Body", "BMI", "Body:BMI", {"x": "1"},
                      "24.5 kg/m²", log=True, save_inputs=True)
    assert state.save_calls == 1
    assert state.data["inputs"]["Body:BMI"] == {"x": "1"}
    assert len(state.data["history"]) == 1
    assert state.data["history"][0]["summary"] == "24.5 kg/m²"


def test_identical_save_replaces_not_duplicates():
    state = make_state({"inputs": {}, "history": []})
    for _ in range(2):
        state.persist_run("Body", "BMI", "Body:BMI", {"x": "1"},
                          "24.5", log=True, save_inputs=True)
    assert len(state.data["history"]) == 1


def test_two_different_saves_both_kept():
    # Regression: a 15-second coalescing window used to overwrite
    # the previous entry when the same tool was saved twice in
    # quick succession with different inputs.
    state = make_state({"inputs": {}, "history": []})
    state.persist_run("Body", "BMI", "Body:BMI", {"x": "1"}, "24.5",
                      log=True, save_inputs=True)
    state.persist_run("Body", "BMI", "Body:BMI", {"x": "2"}, "25.0",
                      log=True, save_inputs=True)
    summaries = [e["summary"] for e in state.data["history"]]
    assert summaries == ["24.5", "25.0"]


def test_delete_then_resave_same_calculation():
    # Regression: deleting an entry used to leave a stale
    # last-signature that silently swallowed the next identical save.
    state = make_state({"inputs": {}, "history": []})
    state.persist_run("Body", "BMI", "Body:BMI", {"x": "1"}, "24.5",
                      log=True, save_inputs=True)
    entry = state.data["history"][0]
    assert state.delete_history_entry(
        entry["ts"], "Body", "BMI", "24.5")
    assert state.data["history"] == []
    state.persist_run("Body", "BMI", "Body:BMI", {"x": "1"}, "24.5",
                      log=True, save_inputs=True)
    assert len(state.data["history"]) == 1


# -- HTTP request hardening ------------------------------------------------

def make_handler(headers, body=b""):
    import app as app_module
    handler = app_module.Handler.__new__(app_module.Handler)
    handler.headers = headers
    handler.rfile = io.BytesIO(body)
    handler.close_connection = False
    return handler


def test_read_json_bad_content_length():
    handler = make_handler({"Content-Length": "not-a-number"})
    assert handler._read_json() == {}


def test_read_json_oversized_closes_connection():
    handler = make_handler({"Content-Length": "2000000"},
                           b"x" * 64)
    assert handler._read_json() == {}
    assert handler.close_connection is True


def test_read_json_valid_body():
    payload = json.dumps({"a": 1}).encode()
    handler = make_handler({"Content-Length": str(len(payload))},
                           payload)
    assert handler._read_json() == {"a": 1}


def test_json_response_is_strict():
    # _json must never emit Infinity/NaN tokens (browser JSON.parse
    # rejects them and the whole app wedges on the loading screen).
    import app as app_module
    handler = app_module.Handler.__new__(app_module.Handler)
    sent = {}
    handler._send = lambda code, body, ctype, extra=None: \
        sent.update(code=code, body=body)
    handler._json(200, {"value": float("inf"), "ok": True})
    parsed = json.loads(sent["body"])  # must not raise
    assert parsed["ok"] is True
    assert parsed["value"] == "inf"  # stringified, not a bare token
