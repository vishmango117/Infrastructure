"""Runner behaviour: confinement, output caps, timeouts, cancellation, file I/O."""
import os
import sys
import time

import pytest

from manager import common, runner as runner_module
from manager.runner import Runner


@pytest.fixture()
def runner(tmp_path):
    return Runner(workspace=str(tmp_path), token="t0ken")


def wait(task, timeout=15):
    deadline = time.time() + timeout
    while task.status == "running" and time.time() < deadline:
        time.sleep(0.02)
    return task.view()


def test_exit_code_and_output(runner):
    task = runner.start([sys.executable, "-c", 'import sys; print("hi"); sys.exit(3)'])
    view = wait(task)
    assert (view["status"], view["exit_code"]) == ("failed", 3)
    assert view["stdout"].strip() == "hi"


def test_success_and_stdin(runner):
    task = runner.start([sys.executable, "-c", "import sys; sys.stdout.write(sys.stdin.read().upper())"],
                        stdin="abc")
    view = wait(task)
    assert (view["status"], view["stdout"]) == ("succeeded", "ABC")


def test_output_is_capped(runner, monkeypatch):
    monkeypatch.setattr(runner_module, "MAX_OUTPUT", 1000)
    task = runner.start([sys.executable, "-c", 'import sys; sys.stdout.write("x"*5000)'])
    view = wait(task)
    assert len(view["stdout"]) == 1000 and view["stdout_truncated"] is True


def test_timeout_kills_the_process_group(runner):
    task = runner.start([sys.executable, "-c", "import time; time.sleep(30)"], timeout_s=0.3)
    view = wait(task)
    assert view["status"] == "timed_out"
    with pytest.raises(ProcessLookupError):
        os.kill(task._proc.pid, 0)


def test_cancel_kills_the_process_group(runner):
    task = runner.start([sys.executable, "-c", "import time; time.sleep(30)"])
    time.sleep(0.2)
    assert task.cancel() is True
    assert task.status == "cancelled"
    with pytest.raises(ProcessLookupError):
        os.kill(task._proc.pid, 0)


def test_cancel_after_completion_is_a_no_op(runner):
    task = runner.start([sys.executable, "-c", "pass"])
    wait(task)
    assert task.cancel() is False
    assert task.status == "succeeded"


def test_cwd_must_stay_inside_workspace(runner):
    with pytest.raises(common.ApiError) as excinfo:
        runner.start(["true"], cwd="../")
    assert excinfo.value.code == "path_outside_workspace"


def test_cwd_missing_directory(runner):
    with pytest.raises(common.ApiError) as excinfo:
        runner.start(["true"], cwd="nope")
    assert excinfo.value.code == "invalid_request"


def test_unknown_executable(runner):
    with pytest.raises(common.ApiError) as excinfo:
        runner.start(["definitely-not-a-command"])
    assert excinfo.value.code == "invalid_request"


def test_rejects_bad_argv_and_timeout(runner):
    for argv in ([], "", None):
        with pytest.raises(common.ApiError):
            runner.start(argv)
    with pytest.raises(common.ApiError):
        runner.start(["true"], timeout_s=0)


def test_file_write_read_and_exclusive_create(runner):
    assert runner.write_file("inbox/t1/a.txt", b"hello") == {"path": os.path.join("inbox", "t1", "a.txt"), "size": 5}
    assert runner.read_file("inbox/t1/a.txt") == b"hello"
    with pytest.raises(common.ApiError) as excinfo:
        runner.write_file("inbox/t1/a.txt", b"again")
    assert excinfo.value.code == "invalid_request"


def test_file_read_missing_and_outside(runner):
    with pytest.raises(common.ApiError) as excinfo:
        runner.read_file("missing.txt")
    assert excinfo.value.code == "not_found"
    with pytest.raises(common.ApiError) as excinfo:
        runner.read_file("../../etc/passwd")
    assert excinfo.value.code == "path_outside_workspace"


def test_unknown_task_is_not_found(runner):
    with pytest.raises(common.ApiError) as excinfo:
        runner.task("0" * 32)
    assert excinfo.value.code == "not_found"
