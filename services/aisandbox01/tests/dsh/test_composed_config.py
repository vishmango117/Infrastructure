"""dsh-sandbox-selection: the composed configuration exposes one option per sandbox, a no-execution
default, and no local execution tools."""
import pytest

import harness
from dshkit import dump_config

# The only enabled `tool-*` host rows this deployment permits: a directory hint and the native executor
# service. Everything that executes, reads files, manages plugins or delegates is disabled by the web
# layer or not mounted at all.
ALLOWED_ENABLED_TOOL_ROWS = {"tool-working-directory", "tool-executor-native"}

# What a preset in this deployment may mount: a persona, the dispatch plugin, and side-effect-free tools.
PRESET_PLUGIN_ALLOWLIST = {
    "@deepseek-ai/dsh-persona",
    "@dsh-local/sandbox-dispatch",
    "@deepseek-ai/dsh-tool-todo",
    "@deepseek-ai/dsh-tool-ask-user",
}


@pytest.fixture(scope="module")
def rows():
    return dump_config()


def row(rows, row_id):
    for entry in rows:
        if entry.get("id") == row_id:
            return entry
    raise AssertionError(f"row {row_id} is missing from the composed configuration")


def plugins_of(entry):
    return (entry.get("config") or {}).get("plugins") or []


def test_default_preset_is_select_sandbox(rows):
    assert (row(rows, "agent-preset-registry")["config"] or {}).get("default") == "select-sandbox"


@pytest.mark.parametrize("sandbox", ["SB1", "SB2", "SB3", "SB4", "SB5"])
def test_each_sandbox_preset_binds_exactly_one_dispatch_row(rows, sandbox):
    preset = row(rows, f"preset-{sandbox.lower()}")
    config = preset["config"]
    assert config["name"] == f"{sandbox} " + {"SB1": "General", "SB2": "Research",
                                              "SB3": "Development", "SB4": "Claude", "SB5": "Strata"}[sandbox]
    dispatchers = [p for p in plugins_of(preset) if p.get("name") == "@dsh-local/sandbox-dispatch"]
    assert len(dispatchers) == 1, config
    assert dispatchers[0]["config"]["sandboxId"] == sandbox
    assert dispatchers[0]["config"]["managerUrl"] == "http://sandbox-manager:8600"


def test_select_sandbox_preset_has_no_execution_tools(rows):
    names = {plugin.get("name") for plugin in plugins_of(row(rows, "preset-select-sandbox"))}
    assert names == {"@deepseek-ai/dsh-persona"}, names


@pytest.mark.parametrize("row_id", ["preset-standard", "preset-ptc", "preset-minimal", "preset-cordis"])
def test_shipped_presets_are_emptied(rows, row_id):
    assert plugins_of(row(rows, row_id)) == []


@pytest.mark.parametrize("row_id", ["preset-select-sandbox", "preset-sb1", "preset-sb2", "preset-sb3", "preset-sb4"])
def test_sandbox_presets_mount_no_local_tools(rows, row_id):
    mounted = [plugin.get("name") for plugin in plugins_of(row(rows, row_id))]
    unexpected = [name for name in mounted if name not in PRESET_PLUGIN_ALLOWLIST]
    assert unexpected == [], f"{row_id} mounts {unexpected}"


def test_no_enabled_tool_row_outside_the_allowlist(rows):
    offenders = [
        entry["id"] for entry in rows
        if isinstance(entry, dict) and not entry.get("disabled")
        and str(entry.get("id", "")).startswith("tool-")
        and entry["id"] not in ALLOWED_ENABLED_TOOL_ROWS
    ]
    assert offenders == [], offenders


def test_lmstudio_route_targets_the_host():
    host = harness.env_values()["INFERENCE_HOST"]
    route = row(dump_config(), "llm-pi-ai")["config"]["providers"]["lmstudio"]
    assert route["baseURL"] == f"http://{host}:1234/v1"
    assert route["api"] == "openai-completions"
    assert route["models"], "no LM Studio models are configured"
