"""Per-sandbox command policy and the API error vocabulary."""
import pytest

from manager import common

ANY = {"mode": "any"}
ALLOW = {"mode": "allowlist", "paths": ["/opt/claude/claude-task"]}


def test_any_allows_anything():
    common.check_command(ANY, ["sh", "-c", "id"])


def test_allowlist_allows_listed_executable():
    common.check_command(ALLOW, ["/opt/claude/claude-task"])


def test_allowlist_rejects_others():
    with pytest.raises(common.ApiError) as excinfo:
        common.check_command(ALLOW, ["sh", "-c", "id"])
    assert excinfo.value.code == "command_not_allowed"
    assert excinfo.value.status == 403


@pytest.mark.parametrize("argv", [[], "", None, [""], ["sh", 3]])
def test_rejects_malformed_argv(argv):
    with pytest.raises(common.ApiError) as excinfo:
        common.check_command(ANY, argv)
    assert excinfo.value.code == "invalid_request"


def test_rejects_missing_policy():
    with pytest.raises(common.ApiError):
        common.check_command(None, ["true"])


@pytest.mark.parametrize("code,status", [
    ("unauthorized", 401), ("command_not_allowed", 403), ("not_found", 404),
    ("unknown_sandbox", 404), ("path_outside_workspace", 400), ("invalid_transfer", 400),
    ("invalid_request", 400), ("too_large", 413), ("sandbox_unavailable", 503),
])
def test_error_status_mapping(code, status):
    error = common.api_error(code, "x")
    assert (error.status, error.code) == (status, code)
    assert common.error_body(code, "x") == {"error": {"code": code, "message": "x"}}


def test_unknown_code_defaults_to_400():
    assert common.api_error("something_new", "x").status == 400
