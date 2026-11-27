"""Operator CLI paths: approve, reject, source missing, too large, restart."""
import hashlib
import os

import pytest

from manager import cli, common


class FakeClient:
    def __init__(self, files=None, fail_put=None):
        self.files = dict(files or {})
        self.puts = []
        self.shutdowns = 0
        self.fail_put = fail_put

    def get_file(self, rel, max_bytes):
        if rel not in self.files:
            raise common.api_error("not_found", "missing")
        data = self.files[rel]
        if len(data) > max_bytes:
            raise common.api_error("too_large", "big")
        return data

    def put_file(self, rel, data):
        if self.fail_put:
            raise common.api_error(self.fail_put, "put failed")
        self.puts.append((rel, data))
        return {"path": rel, "size": len(data)}

    def shutdown(self):
        self.shutdowns += 1
        return {"status": "stopping"}


REGISTRY = {sid: {"id": sid} for sid in common.SANDBOX_IDS}


@pytest.fixture()
def env(tmp_path):
    cfg = common.Config(environ={"STATE_DIR": str(tmp_path), "LOG_DIR": str(tmp_path),
                                 "MAX_TRANSFER_BYTES": "10"})
    store = common.Store(cfg.db_path)
    audit = common.Audit(cfg.audit_path, rotate=False)
    return cfg, store, audit


def test_approve_delivers_and_cleans_staging(env):
    cfg, store, audit = env
    store.create_transfer("x1", "SB2", "dir/report.md", "SB1", "s-1")
    clients = {"SB2": FakeClient({"dir/report.md": b"hello"}), "SB1": FakeClient()}
    assert cli.approve(cfg, store, clients, audit, "x1", out=lambda *_: None) == 0
    assert clients["SB1"].puts == [("inbox/x1/report.md", b"hello")]
    row = store.transfer("x1")
    assert (row["status"], row["sha256"], row["size"]) == (
        "delivered", hashlib.sha256(b"hello").hexdigest(), 5)
    assert os.listdir(cfg.staging_dir) == []


def test_approve_missing_source_fails(env):
    cfg, store, audit = env
    store.create_transfer("x2", "SB3", "gone.csv", "SB4", None)
    clients = {"SB3": FakeClient(), "SB4": FakeClient()}
    assert cli.approve(cfg, store, clients, audit, "x2", out=lambda *_: None) == 1
    assert store.transfer("x2")["reason"] == "source_missing"
    assert clients["SB4"].puts == []
    assert os.listdir(cfg.staging_dir) == []


def test_approve_too_large_fails(env):
    cfg, store, audit = env
    store.create_transfer("x3", "SB3", "big.bin", "SB1", None)
    clients = {"SB3": FakeClient({"big.bin": b"x" * 11}), "SB1": FakeClient()}
    assert cli.approve(cfg, store, clients, audit, "x3", out=lambda *_: None) == 1
    assert store.transfer("x3")["reason"] == "too_large"
    assert clients["SB1"].puts == []
    assert os.listdir(cfg.staging_dir) == []


def test_approve_target_failure_records_reason(env):
    cfg, store, audit = env
    store.create_transfer("x4", "SB2", "a.txt", "SB1", None)
    clients = {"SB2": FakeClient({"a.txt": b"ok"}), "SB1": FakeClient(fail_put="invalid_request")}
    assert cli.approve(cfg, store, clients, audit, "x4", out=lambda *_: None) == 1
    assert store.transfer("x4")["reason"] == "invalid_request"
    assert os.listdir(cfg.staging_dir) == []


def test_approve_requires_pending(env):
    cfg, store, audit = env
    store.create_transfer("x5", "SB2", "a.txt", "SB1", None)
    store.set_transfer("x5", "delivered")
    assert cli.approve(cfg, store, {"SB2": FakeClient(), "SB1": FakeClient()}, audit, "x5",
                       out=lambda *_: None) == 2


def test_approve_unknown_transfer(env):
    cfg, store, audit = env
    assert cli.approve(cfg, store, {}, audit, "nope", out=lambda *_: None) == 2


def test_reject_sets_status_and_copies_nothing(env):
    _, store, audit = env
    store.create_transfer("x6", "SB2", "a.txt", "SB1", None)
    clients = {"SB2": FakeClient({"a.txt": b"data"}), "SB1": FakeClient()}
    assert cli.reject(store, audit, "x6", out=lambda *_: None) == 0
    assert store.transfer("x6")["status"] == "rejected"
    assert clients["SB1"].puts == []


def test_restart_calls_runner_shutdown(env):
    _, store, audit = env
    clients = {sid: FakeClient() for sid in common.SANDBOX_IDS}
    assert cli.restart(REGISTRY, clients, audit, "SB1", out=lambda *_: None) == 0
    assert clients["SB1"].shutdowns == 1
    assert cli.restart(REGISTRY, clients, audit, "SB9", out=lambda *_: None) == 2


def test_list_transfers_empty(env):
    _, store, _ = env
    lines = []
    assert cli.list_transfers(store, out=lines.append) == 0
    assert lines == ["no transfers"]
