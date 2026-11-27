"""HTTP client for sandbox runners, used by the manager server and the operator CLI."""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

from . import common


class RunnerClient:
    def __init__(self, base_url, token, timeout=30):
        self.base = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def _open(self, method, path, body=None, timeout=None):
        headers = {"Authorization": f"Bearer {self.token}"}
        data = body
        if isinstance(body, (dict, list)):
            data = json.dumps(body, separators=(",", ":")).encode()
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        return urllib.request.urlopen(request, timeout=timeout or self.timeout)

    @staticmethod
    def _error(exc):
        try:
            payload = json.loads(exc.read() or b"{}")
            err = payload.get("error") or {}
            code = err.get("code") or "invalid_request"
            message = err.get("message") or f"runner returned HTTP {exc.code}"
        except Exception:
            code, message = "invalid_request", f"runner returned HTTP {exc.code}"
        return common.ApiError(code, message, exc.code if 400 <= exc.code < 600 else None)

    def _call(self, method, path, body=None, timeout=None):
        try:
            with self._open(method, path, body, timeout) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            raise self._error(exc)
        except (urllib.error.URLError, OSError) as exc:
            raise common.api_error("sandbox_unavailable", f"runner unreachable: {exc}")

    def health(self, timeout=None):
        return json.loads(self._call("GET", "/health", timeout=timeout or 5))

    def start_task(self, argv, cwd="", stdin=None, timeout_s=600):
        payload = {"argv": argv, "timeout_s": timeout_s}
        if cwd:
            payload["cwd"] = cwd
        if stdin is not None:
            payload["stdin"] = stdin
        return json.loads(self._call("POST", "/v1/tasks", payload))

    def task_status(self, runner_task_id):
        return json.loads(self._call("GET", f"/v1/tasks/{runner_task_id}"))

    def cancel(self, runner_task_id):
        return json.loads(self._call("POST", f"/v1/tasks/{runner_task_id}/cancel", b""))

    def get_file(self, rel, max_bytes):
        path = "/v1/files?path=" + urllib.parse.quote(rel, safe="")
        try:
            with self._open("GET", path, timeout=300) as response:
                length = response.headers.get("Content-Length")
                if length and int(length) > max_bytes:
                    raise common.api_error("too_large", f"file is {length} bytes; limit is {max_bytes}")
                data = response.read(max_bytes + 1)
        except urllib.error.HTTPError as exc:
            raise self._error(exc)
        except (urllib.error.URLError, OSError) as exc:
            raise common.api_error("sandbox_unavailable", f"runner unreachable: {exc}")
        if len(data) > max_bytes:
            raise common.api_error("too_large", f"file exceeds {max_bytes} bytes")
        return data

    def put_file(self, rel, data):
        path = "/v1/files?path=" + urllib.parse.quote(rel, safe="")
        self._call("PUT", path, data, timeout=300)
        return {"path": rel, "size": len(data)}

    def shutdown(self):
        return json.loads(self._call("POST", "/v1/shutdown", b""))
