"""model-routing: SB1 reaches LM Studio through the egress proxy; every other sandbox is refused."""
import json
import urllib.request

import pytest

import harness


def lmstudio_running():
    try:
        with urllib.request.urlopen("http://127.0.0.1:1234/v1/models", timeout=3) as response:
            return response.status == 200
    except OSError:
        return False


requires_lmstudio = pytest.mark.skipif(not lmstudio_running(), reason="LM Studio is not running on this host")
pytestmark = pytest.mark.requires_lmstudio


def inference_url():
    host = harness.env_values()["INFERENCE_HOST"]
    return f"http://{host}:1234/v1/models"


@requires_lmstudio
def test_sb1_reaches_lmstudio_through_the_proxy():
    result = harness.exec_in("sb1-general", ["sh", "-c",
                                             f'curl -sS -m 15 -w "\\n%{{http_code}}" "{inference_url()}"'])
    body, _, code = result.stdout.rpartition("\n")
    assert code.strip() == "200", result.stdout + result.stderr
    assert "data" in json.loads(body), body


@requires_lmstudio
@pytest.mark.parametrize("sandbox", ["sb2-research", "sb3-development", "sb4-claude"])
def test_other_sandboxes_are_refused(sandbox):
    result = harness.exec_in(sandbox, ["sh", "-c",
                                       f'curl -sS -m 15 -D - -o /dev/null "{inference_url()}"'])
    output = result.stdout + result.stderr
    assert "403" in output and ("ERR_ACCESS_DENIED" in output or "CONNECT tunnel failed" in output), output
