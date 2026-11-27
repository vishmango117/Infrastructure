"""sandbox-manager spec: registry, auth, gating, tasks, files, restart and audit."""
import json
import pathlib
import time

import mgr_harness as h

ALL = list(h.SANDBOXES)


def fsroot():
    return pathlib.Path(__file__).resolve().parents[2]


# --- registry & auth --------------------------------------------------------
def test_lists_every_registered_sandbox():
    status, data = h.api_json("GET", "/v1/sandboxes")
    assert status == 200
    assert [s["id"] for s in data] == ["SB1", "SB2", "SB3", "SB4", "SB5"]
    assert all(s["name"] and s["purpose"] and s["healthy"] for s in data)


def test_unknown_and_miscased_identifiers_rejected():
    before = len([r for r in h.audit_records() if r["event"] == "request_rejected"])
    cases = [
        ("POST", "/v1/sandboxes/SB6/tasks", {"argv": ["true"]}),
        ("POST", "/v1/sandboxes/sb1/tasks", {"argv": ["true"]}),
        ("GET", "/v1/sandboxes/SB9/files?path=a.txt", None),
        ("POST", "/v1/transfers", {"source": "SB9", "target": "SB1", "path": "a"}),
    ]
    for method, path, body in cases:
        status, payload = h.api_json(method, path, body)
        assert status == 404, (path, status, payload)
        assert payload["error"]["code"] == "unknown_sandbox", path
    after = [r for r in h.audit_records() if r["event"] == "request_rejected"][before:]
    assert len(after) >= len(cases)


def test_missing_or_wrong_token_rejected():
    status, payload = h.api_json("GET", "/v1/sandboxes", token=False)
    assert status == 401 and payload["error"]["code"] == "unauthorized"
    assert any(r["event"] == "auth_failed" for r in h.audit_records())


def test_manager_has_no_runtime_socket():
    mounts = h.inspect(h.MANAGER, "{{range .Mounts}}{{.Source}}|{{.Destination}}\n{{end}}")
    assert "docker.sock" not in mounts and "podman.sock" not in mounts
    for sock in ("/var/run/docker.sock", "/run/podman/podman.sock", "/var/run/podman/podman.sock"):
        assert h.compose("exec", "-T", h.MANAGER, "test", "-e", sock, check=False).returncode != 0


# --- dispatch ---------------------------------------------------------------
def test_task_runs_in_the_named_sandbox():
    status, accepted = h.dispatch("SB2", ["sh", "-c", "hostname; id -u; pwd"], session="s-basics")
    assert status == 202 and accepted["sandbox"] == "SB2"
    view = h.poll_task(accepted["task_id"])
    assert view["status"] == "succeeded"
    assert "sb2-research" in view["stdout"]
    assert "10001" in view["stdout"]
    assert "/workspace" in view["stdout"]


def test_cwd_outside_workspace_rejected():
    status, payload = h.dispatch("SB1", ["true"], cwd="../etc")
    assert status == 400 and payload["error"]["code"] == "path_outside_workspace"
    assert any(r["event"] == "access_denied" for r in h.audit_records())


def test_failed_task_reports_exit_code_and_streams():
    status, accepted = h.dispatch("SB3", ["sh", "-c", "echo out; echo err >&2; exit 3"])
    assert status == 202
    view = h.poll_task(accepted["task_id"])
    assert (view["status"], view["exit_code"]) == ("failed", 3)
    assert view["stdout"].strip() == "out" and view["stderr"].strip() == "err"


def test_timeout_terminates_the_task():
    status, accepted = h.dispatch("SB3", ["sh", "-c", "sleep 30"], timeout_s=2)
    assert status == 202
    view = h.poll_task(accepted["task_id"])
    assert view["status"] == "timed_out"
    time.sleep(1)
    assert h.processes_matching("sb3-development", "sleep 30") == 0


def test_cancellation_terminates_the_task():
    status, accepted = h.dispatch("SB1", ["sh", "-c", "sleep 30"], timeout_s=60)
    assert status == 202
    time.sleep(2)
    status, payload = h.api_json("POST", f"/v1/tasks/{accepted['task_id']}/cancel")
    assert status == 200 and payload["status"] == "cancelled"
    time.sleep(1)
    assert h.processes_matching("sb1-general", "sleep 30") == 0
    assert any(r["event"] == "task_cancelled" for r in h.audit_records())


def test_stopped_sandbox_refuses_dispatch():
    h.compose("stop", "sb3-development")
    try:
        status, payload = h.dispatch("SB3", ["true"])
        assert status == 503, payload
        assert payload["error"]["code"] == "sandbox_unavailable"
        assert "SB3" in payload["error"]["message"]
        assert "task_id" not in payload
        assert any(r["event"] == "dispatch_refused" and r["sandbox"] == "SB3"
                   for r in h.audit_records())
    finally:
        h.compose("start", "sb3-development")
        h.wait_manager()
        h.wait_sandbox_healthy("SB3")


def test_restarted_sandbox_marks_running_task_lost():
    status, accepted = h.dispatch("SB2", ["sh", "-c", "sleep 60"], timeout_s=120)
    assert status == 202
    time.sleep(2)
    assert h.cli("restart", "SB2", check=True).returncode == 0
    view = h.poll_task(accepted["task_id"])
    assert view["status"] == "lost"
    assert any(r["event"] == "task_lost" for r in h.audit_records())
    h.wait_sandbox_healthy("SB2")


def test_command_allowlist_rejects_other_commands():
    registry_path = fsroot() / "manager" / "registry.json"
    original = registry_path.read_text()
    data = json.loads(original)
    for entry in data["sandboxes"]:
        if entry["id"] == "SB4":
            entry["command_policy"] = {"mode": "allowlist", "paths": ["/opt/claude/claude-task"]}
    try:
        registry_path.write_text(json.dumps(data, indent=2) + "\n")
        h.restart_manager()
        status, payload = h.dispatch("SB4", ["sh", "-c", "id"])
        assert status == 403, payload
        assert payload["error"]["code"] == "command_not_allowed"
        assert any(r["event"] == "command_denied" and r["sandbox"] == "SB4"
                   for r in h.audit_records())
    finally:
        registry_path.write_text(original)
        h.restart_manager()


# --- files ------------------------------------------------------------------
def test_file_read_returns_exact_bytes():
    h.write_file("sb3-development", "results/out.txt", "payload-42")
    status, body = h.api("GET", "/v1/sandboxes/SB3/files?path=results/out.txt", binary=True)
    assert status == 200 and body == b"payload-42"


def test_file_read_traversal_denied():
    for path in ("../../etc/passwd", "/etc/passwd"):
        status, payload = h.api_json("GET", f"/v1/sandboxes/SB1/files?path={path}")
        assert status == 400 and payload["error"]["code"] == "path_outside_workspace", path
    h.compose("exec", "-T", "sb1-general", "ln", "-sfn", "/etc", "/workspace/link", check=False)
    status, payload = h.api_json("GET", "/v1/sandboxes/SB1/files?path=link/passwd")
    assert status == 400 and payload["error"]["code"] == "path_outside_workspace"
    assert any(r["event"] == "access_denied" for r in h.audit_records())


# --- operator restart -------------------------------------------------------
def test_operator_restart_preserves_workspace_and_changes_boot_id():
    h.write_file("sb1-general", "keep.txt", "stays")
    _, before = h.api_json("GET", "/v1/sandboxes/SB1")
    assert h.cli("restart", "SB1", check=True).returncode == 0
    deadline = time.time() + 120
    while time.time() < deadline:
        _, after = h.api_json("GET", "/v1/sandboxes/SB1")
        if after["healthy"] and after.get("boot_id") and after["boot_id"] != before["boot_id"]:
            break
        time.sleep(2)
    else:
        raise AssertionError("SB1 did not restart with a new boot_id")
    assert h.read_file("sb1-general", "keep.txt") == "stays"
    assert any(r["event"] == "restart_requested" and r["sandbox"] == "SB1"
               for r in h.audit_records())


def test_client_cannot_restart_a_sandbox():
    status, payload = h.api_json("POST", "/v1/sandboxes/SB1/restart")
    assert status == 404
    assert "sb1-general" in h.compose("ps", "--services", "--status", "running").stdout.split()


# --- audit ------------------------------------------------------------------
def test_audit_links_session_sandbox_and_task():
    status, accepted = h.dispatch("SB4", ["sh", "-c", "echo audited"], session="s-audit-1")
    assert status == 202
    h.poll_task(accepted["task_id"])
    records = [r for r in h.audit_records() if r.get("task_id") == accepted["task_id"]]
    events = {r["event"] for r in records}
    assert {"task_submitted", "task_finished"} <= events
    assert all(r["sandbox"] == "SB4" and r["session"] == "s-audit-1" for r in records)


def test_audit_survives_manager_recreation():
    status, accepted = h.dispatch("SB1", ["sh", "-c", "echo persisted"], session="s-persist")
    assert status == 202
    h.poll_task(accepted["task_id"])
    h.recreate_manager()
    records = [r for r in h.audit_records() if r.get("task_id") == accepted["task_id"]]
    assert records and records[0]["sandbox"] == "SB1"
