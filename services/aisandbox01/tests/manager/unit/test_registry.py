"""Registry validation: exactly SB1–SB5, valid policies and runner URLs."""
import json
import pathlib

import pytest

from manager import common


def write(tmp_path, entries):
    path = tmp_path / "registry.json"
    path.write_text(json.dumps({"sandboxes": entries}))
    return str(path)


def entry(sid, policy=None, url=None):
    return {"id": sid, "name": sid, "purpose": "test", "runner_url": url or f"http://sb{sid[-1]}:8700",
            "command_policy": policy or {"mode": "any"}}


def test_accepts_the_registered_sandboxes(tmp_path):
    registry = common.load_registry(write(tmp_path, [entry(s) for s in common.SANDBOX_IDS]))
    assert sorted(registry) == list(common.SANDBOX_IDS)


@pytest.mark.parametrize("ids", [("SB1", "SB2", "SB3"), ("SB1", "SB2", "SB3", "SB4", "SB5", "SB6"),
                                 ("SB1", "SB1", "SB2", "SB3")])
def test_rejects_wrong_sandbox_sets(tmp_path, ids):
    with pytest.raises(ValueError):
        common.load_registry(write(tmp_path, [entry(i) for i in ids]))


def test_rejects_allowlist_without_paths(tmp_path):
    with pytest.raises(ValueError):
        common.load_registry(write(tmp_path, [entry(s, {"mode": "allowlist"}) for s in common.SANDBOX_IDS]))


def test_rejects_unknown_policy_mode(tmp_path):
    with pytest.raises(ValueError):
        common.load_registry(write(tmp_path, [entry(s, {"mode": "sometimes"}) for s in common.SANDBOX_IDS]))


def test_rejects_non_http_runner_url(tmp_path):
    with pytest.raises(ValueError):
        common.load_registry(write(tmp_path, [entry("SB1", url="sb1-general:8700"), *[entry(s) for s in common.SANDBOX_IDS[1:]]]))


def test_rejects_missing_file(tmp_path):
    with pytest.raises(ValueError):
        common.load_registry(str(tmp_path / "nope.json"))


def test_rejects_invalid_json(tmp_path):
    path = tmp_path / "r.json"
    path.write_text("{not json")
    with pytest.raises(ValueError):
        common.load_registry(str(path))


def test_repository_registry_is_valid():
    path = pathlib.Path(__file__).resolve().parents[3] / "manager" / "registry.json"
    registry = common.load_registry(str(path))
    assert sorted(registry) == list(common.SANDBOX_IDS)
