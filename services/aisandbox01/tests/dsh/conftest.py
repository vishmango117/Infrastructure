import pathlib
import sys
import time

import pytest

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import dshkit  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def dsh_ready(stack):
    try:
        if dshkit.dsh_health() == "healthy":
            return
    except AssertionError:
        pass
    dshkit.harness.compose("up", "-d", dshkit.DSH)
    deadline = time.time() + 600
    while time.time() < deadline:
        try:
            if dshkit.dsh_health() == "healthy":
                return
        except AssertionError:
            pass
        time.sleep(5)
    raise AssertionError("dsh did not become healthy")
