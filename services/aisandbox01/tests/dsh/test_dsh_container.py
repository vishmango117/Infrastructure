"""dsh-sandbox-selection: the orchestrator container holds no runtime control and only reaches sandboxes
through the manager."""
import pytest

import harness
from dshkit import DSH, dsh_exec, dsh_health, fetch_status

SOCKETS = ["/var/run/docker.sock", "/run/docker.sock", "/run/podman/podman.sock",
           "/var/run/podman/podman.sock", "/run/containerd/containerd.sock"]


def runner_address(service, suffix):
    networks = harness.inspect(service, "{{range $k, $v := .NetworkSettings.Networks}}{{$k}}={{$v.IPAddress}} {{end}}")
    for pair in networks.split():
        name, address = pair.split("=")
        if name.endswith(suffix):
            return address
    raise AssertionError(f"{service} has no address on {suffix}: {networks}")


def test_dsh_is_healthy():
    assert dsh_health() == "healthy"


def test_dsh_has_no_runtime_socket():
    mounts = harness.inspect(DSH, "{{range .Mounts}}{{.Source}}|{{.Destination}}\n{{end}}")
    assert "docker.sock" not in mounts and "podman.sock" not in mounts
    for socket in SOCKETS:
        assert dsh_exec(["test", "-e", socket]).returncode != 0, socket


def test_dsh_is_not_attached_to_sandbox_networks():
    networks = harness.inspect(DSH, "{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}")
    names = set(networks.split())
    assert names == {"dsh_net-control", "dsh_net-egress"}, names


def test_dsh_cannot_reach_a_runner():
    address = runner_address("sb1-general", "net-sb1")
    assert fetch_status(f"http://{address}:8700/health") == 2, "dsh reached the SB1 runner directly"
    lookup = dsh_exec(["node", "-e",
                       "require('node:dns').promises.lookup('sb1-general')"
                       ".then(() => process.exit(0)).catch(() => process.exit(2))"])
    assert lookup.returncode == 2, "dsh resolved a sandbox container name"


def test_dsh_reaches_the_manager():
    assert fetch_status("http://sandbox-manager:8600/healthz") == 0


def test_credential_file_permissions_once_stored():
    stat = dsh_exec(["sh", "-c", "test -f \"$DSH_HOME/.credentials.yaml\" && stat -c '%a %U' \"$DSH_HOME/.credentials.yaml\""])
    if stat.returncode != 0:
        pytest.skip("no credential store yet: the operator has not stored a provider key")
    mode, owner = stat.stdout.split()
    assert mode == "600" and owner == "dsh", stat.stdout
