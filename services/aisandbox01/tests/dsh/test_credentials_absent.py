"""model-routing: the stored DeepSeek key never leaves the orchestrator."""
import re
import subprocess

import pytest

import harness
from dshkit import DSH, dsh_exec

ENV_FILE_NAMES = ("compose.yaml", "env/macos-podman.env", "env/macos-podman.env.example",
                  "env/ubuntu.env", "env/ubuntu.env.example")


def stored_secrets():
    text = dsh_exec(["sh", "-c", "cat \"$DSH_HOME/.credentials.yaml\" 2>/dev/null"]).stdout
    return sorted(set(re.findall(r"(?:apiKey|api_key|key|token|secret)\s*:\s*['\"]?([A-Za-z0-9_\-.]{16,})", text)))


@pytest.fixture(scope="module")
def secrets():
    values = stored_secrets()
    if not values:
        pytest.skip("no provider key is stored: the operator has not entered one")
    return values


@pytest.mark.parametrize("service", list(harness.SANDBOXES.values()))
def test_sandboxes_cannot_see_the_key(secrets, service):
    for value in secrets:
        environment = harness.inspect(service, "{{range .Config.Env}}{{println .}}{{end}}")
        assert value not in environment, f"{service} environment contains the key"
        found = harness.exec_in(service, ["sh", "-c",
                                          f"grep -rlF -- {value} /workspace /tmp /home 2>/dev/null | head -1"])
        assert found.stdout.strip() == "", f"{service}:{found.stdout.strip()} contains the key"


def test_repository_and_compose_files_are_clean(secrets):
    for value in secrets:
        hits = subprocess.run(["git", "grep", "-lF", "--", value], cwd=harness.ROOT,
                              capture_output=True, text=True)
        assert hits.stdout.strip() == "", f"repository files contain the key: {hits.stdout}"
        for name in ENV_FILE_NAMES:
            path = harness.ROOT / name
            if path.exists():
                assert value not in path.read_text(), f"{name} contains the key"


@pytest.mark.parametrize("service", [*harness.SANDBOXES.values(), "sandbox-manager", "egress-proxy"])
def test_other_containers_are_clean(secrets, service):
    environment = harness.inspect(service, "{{range .Config.Env}}{{println .}}{{end}}")
    for value in secrets:
        assert value not in environment, f"{service} environment contains the key"


def test_dsh_holds_the_key_only_in_its_credential_store(secrets):
    """The key is allowed in DSH_HOME's credential file and nowhere else in the orchestrator."""
    for value in secrets:
        listing = dsh_exec(["sh", "-c",
                            "grep -rlF -- {0} \"$DSH_HOME\" /tmp 2>/dev/null".format(value)]).stdout.split()
        for path in listing:
            assert path.endswith(".credentials.yaml"), f"key found in {path}"
