"""Pytest hooks and session fixtures for the acceptance suites (helpers live in harness.py)."""
import pytest

from harness import HOST, PROXY, SANDBOXES, compose, service_running, wait_running


def pytest_configure(config):
    config.addinivalue_line("markers", "ubuntu_only(reason): enforced only on the Ubuntu Docker host")
    config.addinivalue_line("markers", "requires_lmstudio: needs LM Studio listening on the host")


def pytest_collection_modifyitems(config, items):
    if HOST == "ubuntu":
        return
    for item in items:
        marker = item.get_closest_marker("ubuntu_only")
        if marker:
            item.add_marker(pytest.mark.skip(reason=f"ubuntu_only: {marker.kwargs.get('reason', '')}"))


@pytest.fixture(scope="session", autouse=True)
def stack():
    expected = [*SANDBOXES.values(), PROXY]
    if not all(service_running(service) for service in expected):
        compose("up", "-d")
        wait_running(expected)
    yield
