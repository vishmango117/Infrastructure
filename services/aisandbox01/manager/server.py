"""Sandbox manager HTTP API.

Holds no container-runtime access: work reaches sandboxes only through their runners, and the
only inputs are authenticated HTTP requests and the operator CLI.
"""
from __future__ import annotations

import hmac
import json
import os
import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import common
from .client import RunnerClient


class Manager:
    def __init__(self, cfg):
        self.cfg = cfg
        self.registry = common.load_registry(cfg.registry_path)
        self.store = common.Store(cfg.db_path)
        os.makedirs(cfg.staging_dir, exist_ok=True)
        self.audit = common.Audit(cfg.audit_path)
        self.client_token = common.read_token(cfg.client_token_file)
        self.clients = {
            sid: RunnerClient(entry["runner_url"], common.read_token(cfg.runner_token_file(sid)))
            for sid, entry in self.registry.items()
        }

    # --- helpers ---------------------------------------------------------
    def entry(self, sandbox, session=None):
        entry = self.registry.get(sandbox)
        if not entry:
            self.audit.record("request_rejected", code="unknown_sandbox", sandbox=sandbox,
                              session=session, outcome="denied")
            raise common.api_error("unknown_sandbox", f"{sandbox!r} is not a registered sandbox")
        return entry

    def confine(self, rel, sandbox, session):
        try:
            return common.confine(common.WORKSPACE, rel)
        except common.ApiError as exc:
            self.audit.record("access_denied", code=exc.code, sandbox=sandbox, path=rel,
                              session=session, outcome="denied")
            raise

    def health_of(self, sandbox):
        try:
            return self.clients[sandbox].health(timeout=self.cfg.health_timeout)
        except common.ApiError:
            return None

    def list_sandboxes(self):
        with ThreadPoolExecutor(max_workers=len(self.clients)) as pool:
            healths = dict(zip(self.clients, pool.map(self.health_of, self.clients)))
        return [
            {"id": sid, "name": entry["name"], "purpose": entry["purpose"],
             "healthy": healths[sid] is not None, "boot_id": (healths[sid] or {}).get("boot_id")}
            for sid, entry in self.registry.items()
        ]

    # --- tasks -----------------------------------------------------------
    def dispatch(self, sandbox, body, session=None):
        entry = self.entry(sandbox, session)
        argv = body.get("argv")
        try:
            common.check_command(entry["command_policy"], argv)
        except common.ApiError as exc:
            self.audit.record("command_denied", code=exc.code, sandbox=sandbox, session=session,
                              command=argv[0] if isinstance(argv, list) and argv else None, outcome="denied")
            raise
        cwd = body.get("cwd") or ""
        if cwd:
            self.confine(cwd, sandbox, session)
        timeout = body.get("timeout_s", self.cfg.default_timeout)
        if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or timeout <= 0:
            raise common.api_error("invalid_request", "timeout_s must be a positive number")
        stdin = body.get("stdin")
        if stdin is not None and not isinstance(stdin, str):
            raise common.api_error("invalid_request", "stdin must be a string")
        health = self.health_of(sandbox)
        if health is None:
            self.audit.record("dispatch_refused", code="sandbox_unavailable", sandbox=sandbox,
                              session=session, outcome="denied")
            raise common.api_error("sandbox_unavailable", f"{sandbox} is unavailable")
        started = self.clients[sandbox].start_task(argv, cwd, stdin, min(int(timeout), self.cfg.max_timeout))
        task_id = uuid.uuid4().hex
        self.store.create_task(task_id, sandbox, started["task_id"], argv, cwd,
                               started.get("boot_id") or health.get("boot_id"), session)
        self.audit.record("task_submitted", sandbox=sandbox, task_id=task_id, session=session,
                          command=argv[0], outcome="accepted")
        return {"task_id": task_id, "sandbox": sandbox}

    def refresh(self, row):
        try:
            state = self.clients[row["sandbox"]].task_status(row["runner_task_id"])
        except common.ApiError as exc:
            if exc.code in ("not_found", "sandbox_unavailable"):
                return self.lose(row, exc.code)
            raise
        if state.get("boot_id") != row["boot_id"]:
            return self.lose(row, "sandbox_restarted")
        if state["status"] == "running":
            return row
        self.store.finish_task(row["task_id"], state["status"], state["exit_code"], state["stdout"],
                               state["stderr"], state["stdout_truncated"], state["stderr_truncated"])
        updated = self.store.task(row["task_id"])
        self.audit.record("task_finished", sandbox=row["sandbox"], task_id=row["task_id"],
                          session=row["session"], status=state["status"],
                          exit_code=state["exit_code"], outcome=state["status"])
        return updated

    def lose(self, row, reason):
        self.store.set_task_status(row["task_id"], "lost")
        self.audit.record("task_lost", sandbox=row["sandbox"], task_id=row["task_id"],
                          session=row["session"], reason=reason, outcome="lost")
        return self.store.task(row["task_id"])

    def task_status(self, task_id):
        row = self.store.task(task_id)
        if not row:
            raise common.api_error("not_found", f"unknown task {task_id}")
        if row["status"] not in common.TERMINAL_STATUSES:
            row = self.refresh(row)
        return view_task(row)

    def cancel(self, task_id, session=None):
        row = self.store.task(task_id)
        if not row:
            raise common.api_error("not_found", f"unknown task {task_id}")
        if row["status"] in common.TERMINAL_STATUSES:
            return {"task_id": task_id, "status": row["status"]}
        try:
            self.clients[row["sandbox"]].cancel(row["runner_task_id"])
        except common.ApiError as exc:
            if exc.code not in ("not_found", "sandbox_unavailable"):
                raise
            row = self.lose(row, exc.code)
            return {"task_id": task_id, "status": row["status"]}
        self.audit.record("task_cancelled", sandbox=row["sandbox"], task_id=task_id,
                          session=session, outcome="cancelled")
        return {"task_id": task_id, "status": self.refresh(row)["status"]}

    # --- files -----------------------------------------------------------
    def read_file(self, sandbox, rel, session=None):
        self.entry(sandbox, session)
        self.confine(rel, sandbox, session)
        data = self.clients[sandbox].get_file(rel, self.cfg.max_read)
        self.audit.record("file_read", sandbox=sandbox, path=rel, session=session,
                          bytes=len(data), outcome="ok")
        return data

    # --- transfers -------------------------------------------------------
    def request_transfer(self, body, session=None):
        source, target, path = body.get("source"), body.get("target"), body.get("path")
        for sid in (source, target):
            if not isinstance(sid, str):
                raise common.api_error("invalid_request", "source and target must be sandbox ids")
        self.entry(source, session)
        self.entry(target, session)
        if source == target:
            raise common.api_error("invalid_transfer", "source and target must differ")
        self.confine(path, source, session)
        transfer_id = uuid.uuid4().hex
        self.store.create_transfer(transfer_id, source, path, target, session)
        self.audit.record("transfer_requested", transfer_id=transfer_id, sandbox=source,
                          target=target, path=path, session=session, outcome="pending")
        return {"transfer_id": transfer_id, "status": "pending"}

    def transfer(self, transfer_id):
        row = self.store.transfer(transfer_id)
        if not row:
            raise common.api_error("not_found", f"unknown transfer {transfer_id}")
        return {key: row[key] for key in
                ("transfer_id", "status", "reason", "sha256", "size", "source", "target", "path")}


def view_task(row):
    return {
        "task_id": row["task_id"],
        "sandbox": row["sandbox"],
        "status": row["status"],
        "exit_code": row["exit_code"],
        "stdout": row["stdout"] or "",
        "stderr": row["stderr"] or "",
        "stdout_truncated": bool(row["stdout_truncated"]),
        "stderr_truncated": bool(row["stderr_truncated"]),
    }


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        server_version = "dsh-manager/1"

        def log_message(self, fmt, *args):
            print(f"manager {self.address_string()} {fmt % args}", flush=True)

        def _session(self):
            return self.headers.get("X-DSH-Session")

        def _auth(self):
            header = self.headers.get("Authorization", "")
            token = header[7:].strip() if header.startswith("Bearer ") else ""
            if not hmac.compare_digest(token, app.client_token):
                app.audit.record("auth_failed", source=self.client_address[0],
                                 session=self._session(), outcome="denied")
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
            if length <= 0:
                return {}
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise common.api_error("invalid_request", "body must be a JSON object")
            return body

        def _dispatch(self, method):
            try:
                parsed = urlparse(self.path)
                path, query = parsed.path, parse_qs(parsed.query)
                if path == "/healthz" and method == "GET":
                    return self._json(200, {"status": "ok"})
                self._auth()
                session = self._session()
                if path == "/v1/sandboxes" and method == "GET":
                    return self._json(200, app.list_sandboxes())
                match = re.fullmatch(r"/v1/sandboxes/([A-Za-z0-9]+)", path)
                if match and method == "GET":
                    sandbox = match.group(1)
                    entry = app.entry(sandbox, session)
                    health = app.health_of(sandbox)
                    return self._json(200, {"id": sandbox, "name": entry["name"],
                                            "purpose": entry["purpose"],
                                            "healthy": health is not None,
                                            "boot_id": (health or {}).get("boot_id")})
                match = re.fullmatch(r"/v1/sandboxes/([A-Za-z0-9]+)/tasks", path)
                if match and method == "POST":
                    return self._json(202, app.dispatch(match.group(1), self._body(), session))
                match = re.fullmatch(r"/v1/sandboxes/([A-Za-z0-9]+)/files", path)
                if match and method == "GET":
                    return self._bytes(app.read_file(match.group(1),
                                                     (query.get("path") or [""])[0], session))
                if path == "/v1/transfers" and method == "POST":
                    return self._json(201, app.request_transfer(self._body(), session))
                match = re.fullmatch(r"/v1/transfers/([0-9A-Za-z]+)", path)
                if match and method == "GET":
                    return self._json(200, app.transfer(match.group(1)))
                match = re.fullmatch(r"/v1/tasks/([0-9A-Za-z]+)", path)
                if match and method == "GET":
                    return self._json(200, app.task_status(match.group(1)))
                match = re.fullmatch(r"/v1/tasks/([0-9A-Za-z]+)/cancel", path)
                if match and method == "POST":
                    return self._json(200, app.cancel(match.group(1), session))
                raise common.api_error("not_found", f"no endpoint for {method} {path}")
            except common.ApiError as exc:
                return self._json(exc.status, common.error_body(exc.code, exc.message))
            except json.JSONDecodeError:
                return self._json(400, common.error_body("invalid_request", "body must be JSON"))
            except Exception as exc:  # keep serving after unexpected failures
                return self._json(500, common.error_body("invalid_request", f"internal error: {exc}"))

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

    return Handler


def main():
    cfg = common.Config()
    app = Manager(cfg)
    httpd = ThreadingHTTPServer(("0.0.0.0", cfg.port), make_handler(app))
    httpd.daemon_threads = True
    print(f"manager listening on 0.0.0.0:{cfg.port} sandboxes={sorted(app.registry)}", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
