"""Path confinement: escapes, absolute paths and symlinks must be rejected."""
import os

import pytest

from manager import common


def test_accepts_paths_inside_workspace(tmp_path):
    path, norm = common.confine(str(tmp_path), "a/b.txt")
    assert path == os.path.join(str(tmp_path), "a", "b.txt")
    assert norm == os.path.join("a", "b.txt")


def test_allows_not_yet_existing_leaf(tmp_path):
    path, _ = common.confine(str(tmp_path), "inbox/abc/new.txt")
    assert path.startswith(str(tmp_path))


@pytest.mark.parametrize("rel", ["../etc/passwd", "/etc/passwd", "a/../../x", "", "  ", "a\x00b"])
def test_rejects_escapes_and_invalid_paths(tmp_path, rel):
    with pytest.raises(common.ApiError) as excinfo:
        common.confine(str(tmp_path), rel)
    assert excinfo.value.code == "path_outside_workspace"
    assert excinfo.value.status == 400


def test_rejects_symlink_escape(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("secret")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "link").symlink_to(outside)
    with pytest.raises(common.ApiError) as excinfo:
        common.confine(str(workspace), "link/secret.txt")
    assert excinfo.value.code == "path_outside_workspace"


def test_allows_symlink_inside_workspace(tmp_path):
    (tmp_path / "real").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "real")
    path, _ = common.confine(str(tmp_path), "link/file.txt")
    assert path == os.path.join(str(tmp_path), "real", "file.txt")
