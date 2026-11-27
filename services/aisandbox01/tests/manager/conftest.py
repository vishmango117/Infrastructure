import pathlib
import subprocess
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import mgr_harness as harness  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def stack():
    harness.ensure_stack()
    harness.wait_manager()
    yield
    subprocess.run([harness.RUNTIME, "rm", "-f", harness.CLIENT], capture_output=True)
