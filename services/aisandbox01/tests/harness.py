"""Acceptance-suite helpers: runs assertions inside the live Compose stack.

Environment:
  COMPOSE   compose command (default "podman compose"; Ubuntu: "docker compose")
  ENV_FILE  env file passed to compose (default env/macos-podman.env)
  HOST      "macos" (default) or "ubuntu"; ubuntu_only tests run only on ubuntu
"""
import os
import shlex
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = shlex.split(os.environ.get("COMPOSE", "podman compose"))
RUNTIME = COMPOSE[0]
ENV_FILE = os.environ.get("ENV_FILE", "env/macos-podman.env")
HOST = os.environ.get("HOST", "macos")

SANDBOXES = {"SB1": "sb1-general", "SB2": "sb2-research", "SB3": "sb3-development", "SB4": "sb4-claude"}
# SB5 is deliberately not in SANDBOXES: it has a bridged leg to reach the host's tailnet forwarder.
STRATA = "sb5-strata"
PROXY = "egress-proxy"


def env_values():
    values = {}
    for line in (ROOT / ENV_FILE).read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    return values


TRANSIENT = ("error during connect", "unexpected EOF", "Cannot connect to the Docker daemon")


def _run(cmd, **kwargs):
    """Run a runtime command, retrying the transient Podman API failures a loaded VM produces."""
    attempt = 0
    while True:
        result = subprocess.run(cmd, **kwargs)
        if result.returncode == 0 or attempt >= 6:
            return result
        stderr = result.stderr or ""
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", "replace")
        if not any(text in stderr for text in TRANSIENT):
            return result
        attempt += 1
        time.sleep(5 * attempt)


def compose(*args, check=True, timeout=600):
    result = _run(
        [*COMPOSE, "--env-file", ENV_FILE, *args],
        cwd=ROOT, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL,
    )
    if check and result.returncode != 0:
        raise AssertionError(f"compose {' '.join(args)} failed:\n{result.stdout}\n{result.stderr}")
    return result


def container_name(service):
    return f"dsh-{service}-1"


def exec_in(service, argv, input=None, timeout=120):
    """Run argv inside a running service container; returns CompletedProcess (never raises on exit code).

    Uses `podman exec` on the container name rather than `compose exec`: the same operation with a
    fraction of the API traffic, which matters on a loaded host.
    """
    return _run(
        [RUNTIME, "exec", "-i", container_name(service), *argv],
        capture_output=True, text=True, input=input, timeout=timeout,
    )


def sh(service, script, timeout=120):
    return exec_in(service, ["sh", "-c", script], timeout=timeout)


def container_id(service):
    """Compose project name is fixed (`dsh`), so the container name is deterministic."""
    return container_name(service)


def inspect(service, fmt):
    return _run(
        [RUNTIME, "inspect", "--format", fmt, container_id(service)],
        capture_output=True, text=True, timeout=120,
    ).stdout.strip()


def ip_on(service, network_suffix):
    """IPv4 address of a service on the stack network ending with network_suffix (e.g. 'net-sb1')."""
    nets = inspect(service, "{{range $k, $v := .NetworkSettings.Networks}}{{$k}}={{$v.IPAddress}} {{end}}")
    for pair in nets.split():
        name, addr = pair.split("=")
        if name.endswith(network_suffix):
            return addr
    raise AssertionError(f"{service} has no address on {network_suffix}: {nets}")


def service_running(service):
    return _run([RUNTIME, "inspect", "--format", "{{.State.Running}}", container_name(service)],
                capture_output=True, text=True, timeout=120).stdout.strip() == "true"


def wait_running(services, timeout=180):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if all(service_running(service) for service in services):
            return
        time.sleep(2)
    raise AssertionError(f"services not running after {timeout}s: {services}")
