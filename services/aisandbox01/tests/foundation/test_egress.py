"""sandbox-egress spec: network isolation and per-sandbox outbound policy through the egress proxy.

Proxy denials are identified by Squid's `X-Squid-Error: ERR_ACCESS_DENIED` header, so policy is checked
without needing live upstreams (LM Studio, Anthropic) to answer.
"""
import re
import time

import pytest
from harness import PROXY, ROOT, SANDBOXES, compose, env_values, exec_in, inspect, ip_on, sh

ALL = list(SANDBOXES.values())
CONNECT_PROBE = """
import socket, sys
s = socket.socket(); s.settimeout(4)
try:
    s.connect((sys.argv[1], int(sys.argv[2]))); print("OPEN")
except Exception as e:
    print(type(e).__name__)
"""


def connect(service, host, port):
    return exec_in(service, ["python3", "-c", CONNECT_PROBE, host, str(port)]).stdout.strip()


def request(service, url):
    """Returns (denied_by_proxy, http_code) for a HEAD request through the sandbox's configured proxy."""
    out = sh(service, f"curl -sI -m 20 -D - -o /dev/null -w 'CODE=%{{http_code}}' '{url}'").stdout
    return "ERR_ACCESS_DENIED" in out, int(re.search(r"CODE=(\d+)", out).group(1))


def wait_for_proxy(timeout=60):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if request("sb2-research", "https://example.com")[1] == 200:
            return
        time.sleep(2)
    raise AssertionError("egress proxy did not come back")


@pytest.fixture(scope="module")
def sb1_listener():
    """An HTTP listener on SB1 port 8080 for reachability checks; exits on its own after 5 minutes."""
    compose("exec", "-d", "-T", "sb1-general", "timeout", "300", "python3", "-m", "http.server", "8080")
    for _ in range(30):
        if sh("sb1-general", "curl -s --noproxy '*' -o /dev/null -w '%{http_code}' http://127.0.0.1:8080/").stdout == "200":
            return ip_on("sb1-general", "net-sb1")
        time.sleep(1)
    raise AssertionError("SB1 listener did not start")


# Requirement: Per-sandbox network isolation
@pytest.mark.parametrize("service", ALL[1:])
def test_sandboxes_cannot_reach_each_other(service, sb1_listener):
    assert connect(service, sb1_listener, 8080) != "OPEN"
    assert sh(service, "getent hosts sb1-general").returncode != 0


@pytest.mark.parametrize("service", ALL)
def test_no_direct_internet_route(service):
    assert connect(service, "1.1.1.1", 443) != "OPEN"
    assert sh(service, "curl -s --noproxy '*' -m 8 https://example.com").returncode != 0


@pytest.mark.parametrize("key,service", list(SANDBOXES.items()))
def test_no_route_to_host(key, service):
    gateway = inspect(service, "{{range .NetworkSettings.Networks}}{{.Gateway}}{{end}}") or \
        ip_on(service, f"net-sb{key[-1]}").rsplit(".", 1)[0] + ".1"
    assert connect(service, gateway, 22) != "OPEN", f"{service} reaches host sshd at {gateway}"
    assert sh(service, "getent hosts egress-proxy").returncode == 0  # DNS on the gateway stays available


# Requirement: Outbound HTTP(S) only through the egress proxy
@pytest.mark.parametrize("service", ALL)
def test_proxy_environment_preconfigured(service):
    env = dict(line.split("=", 1) for line in sh(service, "env").stdout.splitlines() if "=" in line)
    for var in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
        assert env.get(var) == "http://egress-proxy:3128", var


# Requirement: Per-sandbox egress policy
def test_sb1_limited_to_inference():
    host = env_values()["INFERENCE_HOST"]
    assert request("sb1-general", f"http://{host}:1234/v1/models")[0] is False
    assert request("sb1-general", "https://example.com")[0] is True


def test_sb2_reaches_public_internet():
    assert request("sb2-research", "https://example.com") == (False, 200)


def test_sb3_registry_allowlist_only():
    assert request("sb3-development", "https://pypi.org/simple/") == (False, 200)
    assert request("sb3-development", "https://example.com")[0] is True


def test_sb4_anthropic_only():
    assert request("sb4-claude", "https://api.anthropic.com")[0] is False
    assert request("sb4-claude", "https://example.com")[0] is True


def test_inference_endpoint_denied_to_other_sandboxes():
    host = env_values()["INFERENCE_HOST"]
    for service in ("sb2-research", "sb3-development", "sb4-claude"):
        assert request(service, f"http://{host}:1234/v1/models")[0] is True, service


# Requirement: Private destinations denied
@pytest.mark.parametrize("url", [
    "http://169.254.169.254/",
    "http://10.0.0.0/",
    "http://172.16.0.0/",
    "http://192.168.0.0/",
    "http://100.64.0.0/",
    "http://host.containers.internal:5000/",
])
def test_private_destinations_denied(url):
    assert request("sb2-research", url)[0] is True


def test_proxy_cannot_reach_another_sandbox(sb1_listener):
    assert request("sb2-research", f"http://{sb1_listener}:8080/")[0] is True


# Requirement: Egress decisions are logged
def test_denied_request_logged_with_source():
    sb1_ip = ip_on("sb1-general", "net-sb1")
    marker = f"denied-{time.time_ns()}.example.com"
    assert request("sb1-general", f"http://{marker}/")[0] is True
    time.sleep(1)
    logs = compose("logs", "--no-color", PROXY).stdout
    lines = [line for line in logs.splitlines() if marker in line]
    assert lines and sb1_ip in lines[-1] and "TCP_DENIED/403" in lines[-1]


# Requirement: Allowlists are configuration
def test_allowlist_change_applies_on_proxy_restart():
    allow = ROOT / "proxy/allow-sb3.txt"
    original = allow.read_text()
    try:
        with allow.open("a") as f:
            f.write("example.com\n")
        compose("restart", PROXY)
        wait_for_proxy()
        assert request("sb3-development", "https://example.com") == (False, 200)
        assert request("sb1-general", "https://example.com")[0] is True
    finally:
        allow.write_text(original)
        compose("restart", PROXY)
        wait_for_proxy()
    assert request("sb3-development", "https://example.com")[0] is True
