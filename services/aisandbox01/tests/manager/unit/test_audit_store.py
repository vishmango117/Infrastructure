"""Audit records and SQLite state."""
import json

from manager import common


def read_records(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def test_audit_record_fields_and_session(tmp_path):
    audit = common.Audit(str(tmp_path / "audit.jsonl"), rotate=False)
    audit.record("task_submitted", sandbox="SB4", task_id="t1", session="s-1", outcome="accepted")
    audit.record("file_read", sandbox="SB3", path="a.txt", outcome="ok")
    records = read_records(tmp_path / "audit.jsonl")
    assert records[0]["event"] == "task_submitted"
    assert records[0]["session"] == "s-1" and records[0]["sandbox"] == "SB4"
    assert "ts" in records[0]
    assert "session" not in records[1]  # omitted when absent


def test_audit_rotation_is_bounded(tmp_path):
    audit = common.Audit(str(tmp_path / "audit.jsonl"))
    handler = audit._logger.handlers[0]
    assert handler.maxBytes == 10 * 1024 * 1024 and handler.backupCount == 10


def test_store_task_lifecycle(tmp_path):
    store = common.Store(str(tmp_path / "state" / "manager.db"))
    store.create_task("t1", "SB2", "r1", ["true"], "", "boot", "s-9")
    row = store.task("t1")
    assert (row["status"], row["sandbox"], row["boot_id"], row["session"]) == ("running", "SB2", "boot", "s-9")
    store.finish_task("t1", "succeeded", 0, "out", "", False, True)
    row = store.task("t1")
    assert (row["status"], row["exit_code"], row["stdout"], row["stderr_truncated"]) == (
        "succeeded", 0, "out", True)
    store.set_task_status("t1", "lost")
    assert store.task("t1")["status"] == "lost"
    assert store.task("missing") is None


def test_store_transfer_lifecycle(tmp_path):
    store = common.Store(str(tmp_path / "manager.db"))
    store.create_transfer("x1", "SB2", "report.md", "SB1", "s-1")
    assert store.transfer("x1")["status"] == "pending"
    assert [row["transfer_id"] for row in store.transfers("pending")] == ["x1"]
    store.set_transfer("x1", "delivered", sha256="abc", size=3)
    row = store.transfer("x1")
    assert (row["status"], row["sha256"], row["size"]) == ("delivered", "abc", 3)
    assert store.transfers("pending") == []
