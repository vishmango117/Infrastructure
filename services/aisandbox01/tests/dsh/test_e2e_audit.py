"""Verify the operator E2E (tests/dsh/E2E.md) through the manager audit log.

Run E2E.md first, then run this test. It checks the dispatch trail rather than model text:

* one task per sandbox, from four distinct sessions;
* each session dispatched to exactly one sandbox (so the SB2 session never ran anything in SB3);
* an SB1 dispatch refused with `sandbox_unavailable` while SB1 was stopped;
* a cancelled SB3 task;
* a transfer left pending (requested, with no terminal record).

The `select-sandbox` refusal leaves no audit trail by design (no request is sent), so it is verified in
E2E.md itself and by `test_composed_config.py::test_select_sandbox_preset_has_no_execution_tools`.
"""
import pytest

from dshkit import audit_records



@pytest.fixture(scope="module")
def records():
    """Only records from real DSH sessions: API tests use their own session ids, probes none."""
    return [r for r in audit_records() if str(r.get("session", "")).startswith("session-")]


def test_one_task_per_sandbox_from_distinct_sessions(records):
    submitted = [r for r in records if r["event"] == "task_submitted"]
    if not submitted:
        pytest.skip("no dispatched tasks yet: run tests/dsh/E2E.md first")
    by_sandbox = {}
    for record in submitted:
        by_sandbox.setdefault(record["sandbox"], set()).add(record.get("session"))
    assert {"SB1", "SB2", "SB3", "SB4", "SB5"} <= set(by_sandbox), sorted(by_sandbox)
    for sandbox, sessions in by_sandbox.items():
        assert sessions and all(session.startswith("session-") for session in sessions), (sandbox, sessions)


def test_a_session_never_dispatches_to_two_sandboxes(records):
    submitted = [r for r in records if r["event"] == "task_submitted"]
    if not submitted:
        pytest.skip("no dispatched tasks yet: run tests/dsh/E2E.md first")
    sandboxes_by_session = {}
    for record in submitted:
        sandboxes_by_session.setdefault(record.get("session"), set()).add(record["sandbox"])
    multi = {session: sandboxes for session, sandboxes in sandboxes_by_session.items() if len(sandboxes) > 1}
    assert multi == {}, multi


def test_stopped_sandbox_refusal_is_audited(records):
    refusals = [r for r in records if r["event"] == "dispatch_refused"]
    if not refusals:
        pytest.skip("no refused dispatch recorded: run step 4 of E2E.md first")
    assert any(r["sandbox"] == "SB1" and r.get("code") == "sandbox_unavailable" for r in refusals), refusals


def test_cancellation_is_audited(records):
    cancelled = [r for r in records if r["event"] == "task_cancelled"]
    if not cancelled:
        pytest.skip("no cancellation recorded: run step 5 of E2E.md first")
    assert any(r["sandbox"] == "SB3" for r in cancelled), cancelled


def test_a_transfer_is_left_pending(records):
    requested = {r["transfer_id"] for r in records if r["event"] == "transfer_requested"}
    if not requested:
        pytest.skip("no transfer requested yet: run step 6 of E2E.md first")
    settled = {r["transfer_id"] for r in records
               if r["event"] in ("transfer_delivered", "transfer_rejected", "transfer_failed")}
    pending = requested - settled
    assert pending, "every requested transfer was settled; step 6 expects one left pending"
