"""sandbox-environments spec: identities, workspace isolation, hardening, limits, images, portability."""
import json
import subprocess
import re
import uuid
from pathlib import Path

import pytest
from harness import ROOT, RUNTIME, SANDBOXES, compose, env_values, exec_in, inspect, sh

ALL = list(SANDBOXES.values())
SIZE = {"k": 1024, "m": 1024**2, "g": 1024**3}


def to_bytes(value):
    return int(value[:-1]) * SIZE[value[-1].lower()] if value[-1].lower() in SIZE else int(value)


# Requirement: Fixed sandbox set
def test_exactly_four_sandboxes_defined_and_running():
    defined = set(compose("config", "--services").stdout.split()) & set(ALL)
    running = set(compose("ps", "--services", "--status", "running").stdout.split()) & set(ALL)
    assert defined == set(ALL)
    assert running == set(ALL)


# Requirement: Dedicated workspace per sandbox
def test_workspace_writable_and_invisible_to_other_sandboxes():
    name = f"probe-{uuid.uuid4().hex}.txt"
    write = sh("sb1-general", f"echo hello > /workspace/{name} && cat /workspace/{name}")
    assert write.returncode == 0 and write.stdout.strip() == "hello"
    try:
        for other in ALL[1:]:
            found = sh(other, f"find / -name {name} 2>/dev/null")
            assert found.stdout.strip() == "", f"{name} visible in {other}"
    finally:
        sh("sb1-general", f"rm -f /workspace/{name}")


# Requirement: Non-root execution without privilege escalation
@pytest.mark.parametrize("service", ALL)
def test_unprivileged_identity_and_no_capabilities(service):
    assert sh(service, "id -u").stdout.strip() == "10001"
    status = sh(service, "grep -E '^(CapEff|CapBnd|CapPrm|NoNewPrivs):' /proc/self/status").stdout
    fields = dict(line.split(":\t") for line in status.strip().splitlines())
    assert int(fields["CapEff"], 16) == 0
    assert int(fields["CapPrm"], 16) == 0
    assert int(fields["CapBnd"], 16) == 0
    assert fields["NoNewPrivs"].strip() == "1"
    assert inspect(service, "{{.HostConfig.Privileged}}") == "false"


@pytest.mark.parametrize("service", ALL)
def test_privileged_operations_denied(service):
    raw = exec_in(service, ["python3", "-c",
                            "import socket; socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP)"])
    assert raw.returncode != 0 and "PermissionError" in raw.stderr
    chown = sh(service, "touch /tmp/c && chown 0:0 /tmp/c")
    assert chown.returncode != 0
    mount = sh(service, "mkdir -p /tmp/m && mount -t tmpfs none /tmp/m")
    assert mount.returncode != 0


@pytest.mark.parametrize("service", ALL)
def test_setuid_escalation_blocked(service):
    assert sh(service, "find / -xdev -perm /6000 -type f 2>/dev/null").stdout.strip() == ""
    su = sh(service, "su -c 'id -u' root </dev/null")
    assert su.returncode != 0 or su.stdout.strip() != "0"
    assert sh(service, "command -v sudo").returncode != 0


# Requirement: Read-only root filesystem
@pytest.mark.parametrize("service", ALL)
def test_system_paths_read_only(service):
    for path in ("/usr/probe", "/etc/probe", "/probe"):
        result = sh(service, f"touch {path}")
        assert result.returncode != 0 and "Read-only file system" in result.stderr, path


@pytest.mark.parametrize("service", ALL)
def test_tmp_is_noexec(service):
    result = sh(service, "cp /bin/true /tmp/t && chmod +x /tmp/t && /tmp/t")
    assert result.returncode != 0 and "Permission denied" in result.stderr


def test_only_sb3_home_is_writable():
    assert sh("sb3-development", "touch /home/sandbox/.probe && rm /home/sandbox/.probe").returncode == 0
    for service in ("sb1-general", "sb2-research", "sb4-claude"):
        assert sh(service, "touch /home/sandbox/.probe").returncode != 0


# Requirement: No container control plane or sensitive host mounts
SOCKETS = ["/var/run/docker.sock", "/run/docker.sock", "/run/podman/podman.sock",
           "/var/run/podman/podman.sock", "/run/containerd/containerd.sock", "/run/user/0/podman/podman.sock"]


@pytest.mark.parametrize("service", ALL)
def test_no_runtime_socket(service):
    checks = " || ".join(f"test -e {s}" for s in SOCKETS)
    assert sh(service, checks).returncode != 0
    assert sh(service, "find / -xdev -type s 2>/dev/null").stdout.strip() == ""


EXPECTED_VOLUMES = {
    "sb1-general": {"/workspace": "ws-general"},
    "sb2-research": {"/workspace": "ws-research"},
    "sb3-development": {"/workspace": "ws-development", "/home/sandbox": "home-development"},
    "sb4-claude": {"/workspace": "ws-claude"},
}


SECRET_DIR = "/run/secrets/"


@pytest.mark.parametrize("service", ALL)
def test_only_assigned_volumes_mounted(service):
    mounts = inspect(service, "{{range .Mounts}}{{.Type}}|{{.Name}}|{{.Destination}}\n{{end}}").splitlines()
    found = {}
    for line in filter(None, mounts):
        kind, name, dest = line.split("|")
        if dest.startswith(SECRET_DIR):
            # Compose file secrets are single read-only files; each sandbox gets only its own runner token.
            assert kind == "bind" and name == "", f"{dest} is not a single-file secret"
            continue
        assert kind == "volume", f"unexpected {kind} mount at {dest}"
        found[dest] = re.sub(r"^dsh_", "", name)
    assert found == EXPECTED_VOLUMES[service]


# Requirement: Resource limits
@pytest.mark.parametrize("key,service", [(k, v) for k, v in SANDBOXES.items()])
def test_limits_match_env_file(key, service):
    env = env_values()
    n = key[-1]
    assert int(inspect(service, "{{.HostConfig.Memory}}")) == to_bytes(env[f"SB{n}_MEM"])
    assert int(inspect(service, "{{.HostConfig.NanoCpus}}")) == int(float(env[f"SB{n}_CPUS"]) * 1e9)
    assert int(inspect(service, "{{.HostConfig.PidsLimit}}")) == int(env["PIDS_LIMIT"])


FORK = """
import os, time, signal
pids, err = [], None
try:
    for _ in range(2000):
        pid = os.fork()
        if pid == 0:
            time.sleep(60); os._exit(0)
        pids.append(pid)
except OSError as e:
    err = e.errno
for pid in pids:
    os.kill(pid, signal.SIGKILL)
for pid in pids:
    os.waitpid(pid, 0)
print(len(pids), err)
"""


def test_pid_limit_enforced_and_isolated():
    limit = int(env_values()["PIDS_LIMIT"])
    result = exec_in("sb2-research", ["python3", "-c", FORK], timeout=180)
    count, err = result.stdout.split()
    assert int(count) < limit and err == "11", result.stdout + result.stderr  # EAGAIN
    assert sh("sb1-general", "true").returncode == 0


# Requirement: No GPU access
@pytest.mark.parametrize("service", ALL)
def test_no_gpu_devices(service):
    assert sh(service, "ls /dev | grep -E '^(nvidia|dri)'").stdout.strip() == ""


# Requirement: Pinned images
def external_image_refs():
    refs = re.findall(r"^FROM\s+(\S+)", (ROOT / "images/sandbox/Containerfile").read_text(), re.M)
    refs = [r for r in refs if "/" in r or ":" in r]  # skip stage names such as ${VARIANT}
    refs += [r for r in re.findall(r"^\s+image:\s*(\S+)", (ROOT / "compose.yaml").read_text(), re.M)
             if not r.startswith("localhost/")]
    return refs


def test_images_pinned_to_multi_arch_index():
    refs = external_image_refs()
    assert refs
    for ref in refs:
        assert "@sha256:" in ref, f"{ref} is not pinned by digest"
        name, digest = ref.split("@")
        repo = name.rsplit(":", 1)[0] if ":" in name.split("/")[-1] else name  # podman rejects tag+digest
        manifest = json.loads(subprocess.run([RUNTIME, "manifest", "inspect", f"{repo}@{digest}"],
                                             capture_output=True, text=True, check=True).stdout)
        archs = {m["platform"]["architecture"] for m in manifest.get("manifests", [])}
        assert {"amd64", "arm64"} <= archs, f"{ref} lacks amd64/arm64: {archs}"


# Requirement: Host-portable definition
def test_compose_file_has_no_host_specific_literals():
    text = (ROOT / "compose.yaml").read_text()
    # Host-layout paths only: in-image paths such as /opt/dsh-healthcheck.mjs are fine.
    for literal in ("/Users/", "/opt/dsh/", "podman-machine", "host.containers.internal"):
        assert literal not in text
    rendered = json.loads(compose("config", "--format", "json").stdout)
    for name, service in rendered["services"].items():
        for volume in service.get("volumes", []):
            if volume["type"] == "bind":
                assert volume["source"].startswith(str(ROOT)), f"{name} binds host path {volume['source']}"
    assert Path(ROOT / "env/macos-podman.env.example").exists() and Path(ROOT / "env/ubuntu.env.example").exists()
