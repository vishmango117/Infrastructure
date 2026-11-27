"""Helpers for the DSH suite. A named module, not conftest, so other suites' conftest modules cannot shadow it."""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))

import harness  # noqa: E402

DSH = "dsh"


def dsh_exec(argv, timeout=120):
    return harness.exec_in(DSH, argv, timeout=timeout)


def node(script, timeout=120):
    return dsh_exec(["node", "-e", script], timeout=timeout)


def fetch_status(url, timeout_ms=8000):
    """0 = 200, 1 = other status, 2 = unreachable."""
    script = (
        f"fetch({url!r}, {{ signal: AbortSignal.timeout({timeout_ms}) }})"
        ".then((r) => process.exit(r.status === 200 ? 0 : 1))"
        ".catch(() => process.exit(2))"
    )
    return node(script).returncode


def dsh_health():
    return harness.inspect(DSH, "{{.State.Health.Status}}")


def audit_records():
    """The manager's JSONL audit log, oldest first."""
    out = harness.exec_in("sandbox-manager", ["cat", "/logs/audit.jsonl"]).stdout
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def dump_config():
    """Parse the composed profile tree, treating !!js tagged scalars as strings."""
    import yaml

    class Loader(yaml.SafeLoader):
        pass

    def tagged(loader, node):
        if isinstance(node, yaml.ScalarNode):
            return loader.construct_scalar(node)
        if isinstance(node, yaml.SequenceNode):
            return loader.construct_sequence(node)
        return loader.construct_mapping(node)

    Loader.add_constructor("tag:yaml.org,2002:js", tagged)
    result = dsh_exec(["dsh", "--profile", "web", "--patch", "/run/dsh/sandbox.patch.yml", "--dump-config"], timeout=180)
    assert result.returncode == 0, result.stderr
    rows = yaml.load(result.stdout, Loader=Loader)
    assert isinstance(rows, list) and rows, "composed config is not a row list"
    return rows
