"""sandbox-environments spec, Requirement: Persistence across restarts."""
import time
import uuid

from harness import PROXY, SANDBOXES, compose, inspect, sh, wait_running

ALL = list(SANDBOXES.values())


def test_workspaces_survive_down_and_up():
    token = uuid.uuid4().hex
    for service in ALL:
        assert sh(service, f"echo {token}-{service} > /workspace/persist.txt").returncode == 0
    compose("down")
    compose("up", "-d")
    wait_running([*ALL, PROXY])
    try:
        for service in ALL:
            assert sh(service, "cat /workspace/persist.txt").stdout.strip() == f"{token}-{service}"
    finally:
        for service in ALL:
            sh(service, "rm -f /workspace/persist.txt")


def test_sb3_user_package_survives_recreation():
    install = sh("sb3-development", "pip install --user --no-cache-dir --quiet six==1.17.0", timeout=300)
    assert install.returncode == 0, install.stderr
    try:
        compose("up", "-d", "--force-recreate", "sb3-development")
        wait_running(["sb3-development"])
        check = sh("sb3-development", "python3 -c 'import six; print(six.__version__)'")
        assert check.stdout.strip() == "1.17.0", check.stderr
    finally:
        sh("sb3-development", "pip uninstall --yes --quiet six", timeout=120)


def test_crashed_sandbox_restarts():
    service = "sb2-research"
    started = inspect(service, "{{.State.StartedAt}}")
    sh(service, "kill -TERM 1")
    deadline = time.time() + 90
    while time.time() < deadline:
        time.sleep(2)
        if inspect(service, "{{.State.Running}}") == "true" and inspect(service, "{{.State.StartedAt}}") != started:
            return
    raise AssertionError(f"{service} was not restarted after its main process exited")
