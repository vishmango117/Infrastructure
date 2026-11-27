"""SSO web access: the proxy is the only door, and the launch token stays out of logs.

These run against the live stack. On macOS that means the dev harness overlay
(`compose.sso-dev.yaml`); when its services are not running the module skips.
"""
import os
import socket
import urllib.error
import urllib.request
from urllib.parse import urlparse

import pytest

from harness import compose, exec_in, service_running

SSO_URL = os.environ.get("SSO_URL", "http://127.0.0.1:8443")
_parsed = urlparse(SSO_URL)
SSO_HOST = _parsed.hostname or "127.0.0.1"
SSO_PORT = _parsed.port or 8443
SSO_AUTHORITY = f"{SSO_HOST}:{SSO_PORT}"
OVERLAY = ("-f", "compose.sso-dev.yaml")


def _sso_up():
    if not (service_running("oauth2-proxy") and service_running("token-gate")):
        return False
    try:
        socket.create_connection((SSO_HOST, SSO_PORT), timeout=3).close()
        return True
    except OSError:
        return False


pytestmark = pytest.mark.skipif(not _sso_up(), reason="SSO stack not running (compose.sso-dev.yaml)")


def _get(path="/", host=None):
    host = host or SSO_AUTHORITY
    """GET without following redirects, so the proxy's own response is what gets asserted."""

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    request = urllib.request.Request(SSO_URL + path, headers={"Host": host})
    opener = urllib.request.build_opener(NoRedirect)
    try:
        return opener.open(request, timeout=10)
    except urllib.error.HTTPError as error:
        return error


def test_unauthenticated_request_is_sent_to_keycloak():
    response = _get("/")
    assert response.status in (302, 303, 307)
    location = response.headers["location"]
    assert "/realms/" in location
    assert "protocol/openid-connect/auth" in location
    assert b"New Session" not in response.read()


def test_no_host_port_serves_dsh():
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", 3080), timeout=3).close()


def test_launch_token_absent_from_proxy_and_gate_logs():
    token = exec_in("dsh", ["cat", "/run/dsh/launch-token"]).stdout.strip()
    assert token, "the renderer must hand the launch token to the gate volume"
    logs = compose(*OVERLAY, "logs", "--no-color", "token-gate", "oauth2-proxy", check=False)
    assert token not in logs.stdout
    assert token not in logs.stderr
