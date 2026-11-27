"""SB5 "strata": reaches a tailnet service through the host, and only that way.

The host runs `scripts/tailnet-forward.sh` (host.docker.internal:<port>) because containers cannot route
into the host's Tailscale interface. These tests assert both halves: the host path works, and the sandbox
itself has no direct tailnet route.
"""
import os
import socket

import pytest

from harness import STRATA, env_values, exec_in, service_running

STRATA_URL = env_values().get("STRATA_BASE_URL") or "http://host.docker.internal:47832/v1"
STRATA_KEY = env_values().get("STRATA_API_KEY", "")
TAILNET_IP = os.environ.get("STRATA_TAILNET_IP", "")


def _forwarder_up():
    host = "127.0.0.1"
    port = int(STRATA_URL.rsplit(":", 1)[-1].split("/", 1)[0])
    try:
        socket.create_connection((host, port), timeout=3).close()
        return True
    except OSError:
        return False


pytestmark = pytest.mark.skipif(
    not service_running(STRATA) or not _forwarder_up(),
    reason="SB5 or the host tailnet forwarder is not running",
)


def test_reaches_strata_through_the_host():
    if not STRATA_KEY:
        pytest.skip("STRATA_API_KEY not set")
    # The key stays in the sandbox environment; only the request is formed here.
    result = exec_in(STRATA, ["sh", "-lc",
                              f'curl -sS -m 10 -o /dev/null -w "%{{http_code}}" '
                              f'-H "Authorization: Bearer $STRATA_API_KEY" "{STRATA_URL}/models"'])
    assert result.stdout.strip() == "200", result.stderr


def test_has_no_direct_tailnet_route():
    if not TAILNET_IP:
        pytest.skip("set STRATA_TAILNET_IP to the strata box tailnet address")
    # The request goes to Squid, which denies CGNAT destinations, so the tailnet is only reachable via
    # the host forwarder and never from the sandbox's own network path.
    result = exec_in(STRATA, ["curl", "-sS", "-m", "8", "-o", "/dev/null", "-w", "%{http_code}",
                              f"http://{TAILNET_IP}:47832/v1/models"])
    assert result.stdout.strip() in ("403", "000"), result.stdout
