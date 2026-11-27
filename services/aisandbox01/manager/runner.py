"""In-sandbox runner: executes tasks confined to /workspace and serves bounded file I/O.

Runs as UID 10001 under tini. Started by the manager over the sandbox network; every request
must carry that sandbox's runner token. There is no container-runtime access here.
"""
from __future__ import annotations

import hmac
import json
import os
import re
import signal
import subprocess
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import common

MAX_OUTPUT = int(os.environ.get("MAX_OUTPUT_BYTES", str(1024 * 1024)))
MAX_FILE = int(os.environ.get("MAX_FILE_BYTES", str(256 * 1024 * 1024)))
RETENTION = int(os.environ.get("TASK_RETENTION", "200"))
BOOT_ID = uuid.uuid4().hex


class Task:
    """One process group with capped output, a timeout and cancellation."""

    def __init__(self, argv, cwd, timeout_s, stdin=None):
        self.id = uuid.uuid4().hex
        self.argv = argv
        self.cwd = cwd
        self.timeout_s = timeout_s
        self.stdin = stdin
        self.status = "running"
        self.exit_code = None
        self.stdout = bytearray()
        self.stderr = bytearray()
        self.stdout_truncated = False
        self.stderr_truncated = False
        self.kill_reason = None
        self.created_at = time.time()
        self.finished_at = None
        self._proc = None
        self._drains = []

    def start(self):
        try:
            self._proc = subprocess.Popen(
                self.argv, cwd=self.cwd,
                stdin=subprocess.PIPE if self.stdin is not None else subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                start_new_session=True, close_fds=True, env=_child_env(),
            )
        except FileNotFoundError:
            raise common.api_error("invalid_request", f"executable not found: {self.argv[0]}")
        except PermissionError:
            raise common.api_error("invalid_request", f"executable not permitted: {self.argv[0]}")
        if self.stdin is not None:
            try:
                self._proc.stdin.write(self.stdin.encode())
                self._proc.stdin.close()
            except (BrokenPipeError, ValueError):
                pass
        self._drains = [
            threading.Thread(target=self._drain, args=(self._proc.stdout, "stdout"), daemon=True),
            threading.Thread(target=self._drain, args=(self._proc.stderr, "stderr"), daemon=True),
        ]
        monitor = threading.Thread(target=self._monitor, daemon=True)
        for thread in [*self._drains, monitor]:
            thread.start()
        return self

    def _drain(self, stream, name):
        buf = getattr(self, name)
        truncated = False
        while True:
            chunk = stream.read(65536)
            if not chunk:
                break
            room = MAX_OUTPUT - len(buf)
            if room > 0:
                buf.extend(chunk[:room])
            if len(chunk) > room:
                truncated = True
        setattr(self, name + "_truncated", truncated)

    def _request_kill(self, reason):
        if self.status != "running" or self._proc.poll() is not None:
            return False
        self.kill_reason = reason
        try:
            os.killpg(self._proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            return False
        return True

    def _wait_dead(self):
        try:
            return self._proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(self._proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            return self._proc.wait()

    def _monitor(self):
        try:
            rc = self._proc.wait(timeout=self.timeout_s)
        except subprocess.TimeoutExpired:
            self._request_kill("timed_out")
            rc = self._wait_dead()
        if self.kill_reason:
            status = self.kill_reason
        else:
            status = "succeeded" if rc == 0 else "failed"
        self.status, self.exit_code, self.finished_at = status, rc, time.time()
        for thread in self._drains:
            thread.join(timeout=2)

    def cancel(self):
        if not self._request_kill("cancelled"):
            return False
        deadline = time.time() + 5
        while self.status == "running" and time.time() < deadline:
            time.sleep(0.05)
        return True

    def view(self):
        return {
            "task_id": self.id,
            "status": self.status,
            "exit_code": self.exit_code,
            "stdout": bytes(self.stdout).decode("utf-8", "replace"),
            "stderr": bytes(self.stderr).decode("utf-8", "replace"),
            "stdout_truncated": self.stdout_truncated,
            "stderr_truncated": self.stderr_truncated,
            "boot_id": BOOT_ID,
        }


def _child_env():
    """Pass the documented proxy variables through to tasks, nothing else that looks sensitive."""
    keep = ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "PYTHONPATH",
            "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy",
            "INFERENCE_URL", "STRATA_BASE_URL", "STRATA_API_KEY")
    return {k: os.environ[k] for k in keep if k in os.environ}


class Runner:
    """Task registry and workspace-confined file access."""

    def __init__(self, workspace=common.WORKSPACE, token=None):
        self.workspace = workspace
        self.token = token
        self._tasks = {}
        self._order = []
        self._lock = threading.Lock()

    def start(self, argv, cwd="", timeout_s=600, stdin=None):
        if not isinstance(argv, list) or not argv or not all(isinstance(a, str) and a for a in argv):
            raise common.api_error("invalid_request", "argv must be a non-empty list of non-empty strings")
        if not isinstance(timeout_s, (int, float)) or timeout_s <= 0:
            raise common.api_error("invalid_request", "timeout_s must be a positive number")
        workdir = self.workspace
        if cwd:
            path, _ = common.confine(self.workspace, cwd)
            if not os.path.isdir(path):
                raise common.api_error("invalid_request", f"cwd {cwd!r} is not a directory in the workspace")
            workdir = path
        if stdin is not None and not isinstance(stdin, str):
            raise common.api_error("invalid_request", "stdin must be a string")
        task = Task(argv, workdir, int(timeout_s), stdin)
        task.start()
        with self._lock:
            self._tasks[task.id] = task
            self._order.append(task.id)
            expired = [tid for tid in self._order[:-RETENTION]
                       if self._tasks[tid].status in common.TERMINAL_STATUSES]
            for tid in expired:
                self._tasks.pop(tid, None)
                self._order.remove(tid)
        return task

    def task(self, task_id):
        with self._lock:
            task = self._tasks.get(task_id)
        if not task:
            raise common.api_error("not_found", f"unknown task {task_id}")
        return task

    def read_file(self, rel):
        path, norm = common.confine(self.workspace, rel)
        if not os.path.isfile(path):
            raise common.api_error("not_found", f"no such file: {norm}")
        size = os.path.getsize(path)
        if size > MAX_FILE:
            raise common.api_error("too_large", f"file is {size} bytes; limit is {MAX_FILE}")
        with open(path, "rb") as handle:
            return handle.read()

    def write_file(self, rel, data):
        path, norm = common.confine(self.workspace, rel)
        if len(data) > MAX_FILE:
            raise common.api_error("too_large", f"payload exceeds {MAX_FILE} bytes")
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError:
            raise common.api_error("invalid_request", f"{norm} already exists")
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        return {"path": norm, "size": len(data)}


def make_handler(runner):
    class Handler(BaseHTTPRequestHandler):
        server_version = "dsh-runner/1"

        def log_message(self, fmt, *args):
            print(f"runner {self.address_string()} {fmt % args}", flush=True)

        def _auth(self):
            header = self.headers.get("Authorization", "")
            token = header[7:].strip() if header.startswith("Bearer ") else ""
            if not runner.token or not hmac.compare_digest(token, runner.token):
                raise common.api_error("unauthorized", "missing or invalid bearer token")

        def _json(self, status, payload):
            body = json.dumps(payload, separators=(",", ":")).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _bytes(self, payload):
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def _body(self):
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                raise common.api_error("invalid_request", "invalid Content-Length")
            if length < 0 or length > MAX_FILE + 1024:
                raise common.api_error("too_large", f"request body exceeds {MAX_FILE} bytes")
            return self.rfile.read(length) if length else b""

        def _json_body(self):
            raw = self._body()
            try:
                body = json.loads(raw or b"{}")
            except json.JSONDecodeError:
                raise common.api_error("invalid_request", "body must be JSON")
            if not isinstance(body, dict):
                raise common.api_error("invalid_request", "body must be a JSON object")
            return body

        def _dispatch(self, method):
            try:
                parsed = urlparse(self.path)
                path, query = parsed.path, parse_qs(parsed.query)
                if path == "/health" and method == "GET":
                    self._auth()
                    return self._json(200, {"status": "ok", "boot_id": BOOT_ID})
                if path == "/v1/tasks" and method == "POST":
                    self._auth()
                    body = self._json_body()
                    task = runner.start(body.get("argv"), body.get("cwd", ""),
                                        body.get("timeout_s", 600), body.get("stdin"))
                    return self._json(202, {"task_id": task.id, "boot_id": BOOT_ID})
                match = re.fullmatch(r"/v1/tasks/([0-9a-f]+)", path)
                if match and method == "GET":
                    self._auth()
                    return self._json(200, runner.task(match.group(1)).view())
                match = re.fullmatch(r"/v1/tasks/([0-9a-f]+)/cancel", path)
                if match and method == "POST":
                    self._auth()
                    task = runner.task(match.group(1))
                    cancelled = task.cancel()
                    return self._json(200, {"task_id": task.id, "status": task.status, "cancelled": cancelled})
                if path == "/v1/files":
                    self._auth()
                    rel = (query.get("path") or [""])[0]
                    if method == "GET":
                        return self._bytes(runner.read_file(rel))
                    if method == "PUT":
                        return self._json(200, runner.write_file(rel, self._body()))
                if path == "/v1/shutdown" and method == "POST":
                    self._auth()
                    self._json(200, {"status": "stopping"})
                    threading.Timer(0.2, lambda: os._exit(0)).start()
                    return None
                raise common.api_error("not_found", f"no endpoint for {method} {path}")
            except common.ApiError as exc:
                return self._json(exc.status, common.error_body(exc.code, exc.message))
            except Exception as exc:  # keep the runner serving after unexpected failures
                return self._json(500, common.error_body("invalid_request", f"internal error: {exc}"))

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

        def do_PUT(self):
            self._dispatch("PUT")

    return Handler


def main():
    token = common.read_token(os.environ.get("RUNNER_TOKEN_FILE", "/run/secrets/runner-token"))
    runner = Runner(token=token)
    port = int(os.environ.get("PORT", "8700"))
    httpd = ThreadingHTTPServer(("0.0.0.0", port), make_handler(runner))
    httpd.daemon_threads = True
    print(f"runner listening on 0.0.0.0:{port} workspace={runner.workspace} boot_id={BOOT_ID}", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
