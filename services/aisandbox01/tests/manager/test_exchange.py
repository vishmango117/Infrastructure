"""sandbox-file-exchange spec: pending requests, operator approval, delivery, cleanup."""
import hashlib
import json
import pathlib
import time

import mgr_harness as h


def request_transfer(source, target, path, session=None):
    return h.api_json("POST", "/v1/transfers",
                      {"source": source, "target": target, "path": path}, session=session)


def transfer_state(transfer_id):
    return h.api_json("GET", f"/v1/transfers/{transfer_id}")


def inbox_files(sandbox):
    return h.workspace_files(sandbox, "/workspace/inbox")


def test_request_is_pending_and_copies_nothing():
    h.write_file("sb2-research", "report.md", "draft")
    before = inbox_files("sb1-general")
    status, created = request_transfer("SB2", "SB1", "report.md", session="s-x1")
    assert (status, created["status"]) == (201, "pending")
    assert inbox_files("sb1-general") == before
    assert any(r["event"] == "transfer_requested" and r["transfer_id"] == created["transfer_id"]
               for r in h.audit_records())


def test_invalid_transfers_rejected_at_request_time():
    h.write_file("sb2-research", "a.txt", "x")
    cases = [
        ({"source": "SB9", "target": "SB1", "path": "a.txt"}, "unknown_sandbox", 404),
        ({"source": "SB2", "target": "SB2", "path": "a.txt"}, "invalid_transfer", 400),
        ({"source": "SB2", "target": "SB1", "path": "../etc/passwd"}, "path_outside_workspace", 400),
    ]
    for body, code, expected in cases:
        status, payload = h.api_json("POST", "/v1/transfers", body)
        assert (status, payload["error"]["code"]) == (expected, code), body


def test_approval_delivers_matching_bytes():
    h.write_file("sb3-development", "data.csv", "a,b\n1,2\n")
    source_sha = h.file_sha256("sb3-development", "data.csv")
    _, created = request_transfer("SB3", "SB4", "data.csv")
    pending = h.cli("transfers", "list", check=True).stdout
    assert created["transfer_id"] in pending
    assert h.cli("transfers", "approve", created["transfer_id"], check=True).returncode == 0
    status, state = transfer_state(created["transfer_id"])
    assert (status, state["status"], state["sha256"]) == (200, "delivered", source_sha)
    target = f"inbox/{created['transfer_id']}/data.csv"
    assert h.read_file("sb4-claude", target) == "a,b\n1,2\n"
    assert h.file_sha256("sb4-claude", target) == source_sha
    assert h.staging_files() == []


def test_rejection_copies_nothing():
    h.write_file("sb2-research", "private.txt", "secret")
    _, created = request_transfer("SB2", "SB1", "private.txt")
    before = inbox_files("sb1-general")
    assert h.cli("transfers", "reject", created["transfer_id"], check=True).returncode == 0
    assert transfer_state(created["transfer_id"])[1]["status"] == "rejected"
    assert inbox_files("sb1-general") == before
    assert h.staging_files() == []


def test_client_cannot_approve_or_change_status():
    h.write_file("sb2-research", "b.txt", "x")
    _, created = request_transfer("SB2", "SB1", "b.txt")
    for method, path in (("POST", f"/v1/transfers/{created['transfer_id']}/approve"),
                         ("POST", f"/v1/transfers/{created['transfer_id']}/reject")):
        status, _ = h.api_json(method, path)
        assert status == 404, path
    assert transfer_state(created["transfer_id"])[1]["status"] == "pending"


def test_source_removed_before_approval_fails():
    h.write_file("sb2-research", "gone.txt", "x")
    _, created = request_transfer("SB2", "SB1", "gone.txt")
    h.compose("exec", "-T", "sb2-research", "rm", "-f", "gone.txt", check=True)
    assert h.cli("transfers", "approve", created["transfer_id"]).returncode == 1
    _, state = transfer_state(created["transfer_id"])
    assert (state["status"], state["reason"]) == ("failed", "source_missing")
    assert h.staging_files() == []


def test_oversized_file_fails_without_partial_delivery():
    h.write_file("sb2-research", "big.bin", "y" * 2048)
    before = inbox_files("sb1-general")
    _, created = request_transfer("SB2", "SB1", "big.bin")
    # The approval step enforces the configured transfer limit (environment-based, design D6).
    result = h.cli("transfers", "approve", created["transfer_id"], env={"MAX_TRANSFER_BYTES": "1024"})
    assert result.returncode == 1, result.stdout + result.stderr
    _, state = transfer_state(created["transfer_id"])
    assert (state["status"], state["reason"]) == ("failed", "too_large")
    assert inbox_files("sb1-general") == before
    assert h.staging_files() == []
