"""Shared primitives for the sandbox manager and the in-sandbox runner.

Nothing here holds deployment-specific values: configuration comes from the environment (Config)
and the registry file, so the same code runs in both containers and under unit tests.
"""
from __future__ import annotations

import json
import logging
import logging.handlers
import os
import re
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

WORKSPACE = "/workspace"
SANDBOX_IDS = ("SB1", "SB2", "SB3", "SB4", "SB5")
TOKEN_FILES = {sid: f"runner-token-sb{n}" for n, sid in enumerate(SANDBOX_IDS, start=1)}
TERMINAL_STATUSES = frozenset({"succeeded", "failed", "timed_out", "cancelled", "lost"})

STATUS_BY_CODE = {
    "unauthorized": 401,
    "command_not_allowed": 403,
    "not_found": 404,
    "unknown_sandbox": 404,
    "path_outside_workspace": 400,
    "invalid_transfer": 400,
    "invalid_request": 400,
    "too_large": 413,
    "sandbox_unavailable": 503,
}


class ApiError(Exception):
    """An expected failure carrying a stable code from the API vocabulary."""

    def __init__(self, code, message, status=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status or STATUS_BY_CODE.get(code, 400)


def api_error(code, message):
    return ApiError(code, message)


def error_body(code, message):
    return {"error": {"code": code, "message": message}}


# --- path confinement -------------------------------------------------------

def confine(root, rel):
    """Resolve `rel` inside `root`, rejecting absolute paths, NUL bytes and symlink escapes.

    Returns (absolute_path, normalized_relative_path). Non-existent leaf paths are allowed
    (the parent's symlinks are still resolved), so writers can create new files.
    """
    if not isinstance(rel, str) or not rel.strip():
        raise api_error("path_outside_workspace", "path must be a non-empty relative path")
    if "\x00" in rel or rel.startswith("/"):
        raise api_error("path_outside_workspace", "path must be relative to the workspace")
    root_real = os.path.realpath(root)
    candidate = os.path.realpath(os.path.join(root_real, rel))
    if candidate != root_real and not candidate.startswith(root_real + os.sep):
        raise api_error("path_outside_workspace", "path escapes the workspace")
    return candidate, os.path.relpath(candidate, root_real)


# --- command policy ---------------------------------------------------------

def check_command(policy, argv):
    """Enforce a registry entry's command policy against an argv list."""
    if not isinstance(argv, list) or not argv or not all(isinstance(a, str) and a for a in argv):
        raise api_error("invalid_request", "argv must be a non-empty list of non-empty strings")
    if not isinstance(policy, dict):
        raise api_error("invalid_request", "sandbox has no command policy")
    mode = policy.get("mode")
    if mode == "any":
        return
    if mode == "allowlist":
        allowed = policy.get("paths") or []
        if argv[0] not in allowed:
            raise api_error("command_not_allowed", f"{argv[0]} is not allowed in this sandbox")
        return
    raise api_error("invalid_request", f"unknown command policy mode {mode!r}")


# --- registry ---------------------------------------------------------------

def load_registry(path):
    """Load and validate the fixed SB1–SB4 registry. Returns {id: entry}."""
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read registry {path}: {exc}") from exc
    entries = data.get("sandboxes") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        raise ValueError("registry must be an object with a 'sandboxes' list")
    ids = [e.get("id") for e in entries if isinstance(e, dict)]
    if sorted(ids) != sorted(SANDBOX_IDS):
        raise ValueError(f"registry must list exactly {', '.join(SANDBOX_IDS)}; got {ids}")
    registry = {}
    for entry in entries:
        sid = entry["id"]
        for field in ("name", "purpose", "runner_url"):
            if not isinstance(entry.get(field), str) or not entry[field].strip():
                raise ValueError(f"{sid}: '{field}' must be a non-empty string")
        if not re.match(r"^https?://[^\s/]+/?$", entry["runner_url"]):
            raise ValueError(f"{sid}: runner_url must be an http(s) base URL")
        policy = entry.get("command_policy")
        if not isinstance(policy, dict) or policy.get("mode") not in ("any", "allowlist"):
            raise ValueError(f"{sid}: command_policy.mode must be 'any' or 'allowlist'")
        if policy["mode"] == "allowlist":
            paths = policy.get("paths")
            if not isinstance(paths, list) or not all(isinstance(p, str) and p.startswith("/") for p in paths):
                raise ValueError(f"{sid}: allowlist paths must be absolute executable paths")
        registry[sid] = entry
    return registry


# --- configuration ----------------------------------------------------------

class Config:
    """Deployment configuration from environment variables (defaults match compose.yaml)."""

    def __init__(self, environ=None):
        env = os.environ if environ is None else environ
        self.registry_path = env.get("REGISTRY_PATH", "/etc/manager/registry.json")
        self.state_dir = env.get("STATE_DIR", "/state")
        self.log_dir = env.get("LOG_DIR", "/logs")
        self.runner_token_dir = env.get("RUNNER_TOKEN_DIR", "/run/secrets")
        self.client_token_file = env.get("CLIENT_TOKEN_FILE", "/run/secrets/client-token")
        self.port = int(env.get("PORT", "8600"))
        self.max_read = int(env.get("MAX_READ_BYTES", str(16 * 1024 * 1024)))
        self.max_transfer = int(env.get("MAX_TRANSFER_BYTES", str(256 * 1024 * 1024)))
        self.default_timeout = int(env.get("DEFAULT_TIMEOUT_S", "600"))
        self.max_timeout = int(env.get("MAX_TIMEOUT_S", "3600"))
        self.health_timeout = float(env.get("HEALTH_TIMEOUT_S", "3"))

    @property
    def db_path(self):
        return os.path.join(self.state_dir, "manager.db")

    @property
    def staging_dir(self):
        return os.path.join(self.state_dir, "staging")

    @property
    def audit_path(self):
        return os.path.join(self.log_dir, "audit.jsonl")

    def runner_token_file(self, sandbox):
        return os.path.join(self.runner_token_dir, TOKEN_FILES[sandbox])


def read_token(path):
    try:
        token = Path(path).read_text().strip()
    except OSError as exc:
        raise RuntimeError(f"cannot read token file {path}: {exc}") from exc
    if not token:
        raise RuntimeError(f"token file {path} is empty")
    return token


# --- persistence ------------------------------------------------------------

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    task_id TEXT PRIMARY KEY, sandbox TEXT NOT NULL, runner_task_id TEXT NOT NULL,
    argv TEXT NOT NULL, cwd TEXT, status TEXT NOT NULL, exit_code INTEGER,
    stdout TEXT, stderr TEXT, stdout_truncated INTEGER, stderr_truncated INTEGER,
    boot_id TEXT, session TEXT, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS transfers (
    transfer_id TEXT PRIMARY KEY, source TEXT NOT NULL, path TEXT NOT NULL, target TEXT NOT NULL,
    status TEXT NOT NULL, reason TEXT, sha256 TEXT, size INTEGER, session TEXT,
    created_at REAL NOT NULL, updated_at REAL NOT NULL
);
"""


class Store:
    """SQLite state shared by the manager server and the operator CLI (WAL, short writes)."""

    def __init__(self, path):
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, timeout=30, check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        with self._lock:
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.executescript(SCHEMA)

    def _write(self, sql, params=()):
        with self._lock:
            cursor = self._db.execute(sql, params)
            return cursor.rowcount

    def _one(self, sql, params=()):
        with self._lock:
            rows = self._db.execute(sql, params).fetchall()
        return dict(rows[0]) if rows else None

    def _all(self, sql, params=()):
        with self._lock:
            rows = self._db.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    # tasks
    def create_task(self, task_id, sandbox, runner_task_id, argv, cwd, boot_id, session):
        self._write(
            "INSERT INTO tasks(task_id, sandbox, runner_task_id, argv, cwd, status, boot_id, session, created_at)"
            " VALUES(?,?,?,?,?,'running',?,?,?)",
            (task_id, sandbox, runner_task_id, json.dumps(argv), cwd or "", boot_id, session, _now()),
        )

    def task(self, task_id):
        return self._one("SELECT * FROM tasks WHERE task_id=?", (task_id,))

    def finish_task(self, task_id, status, exit_code, stdout, stderr, stdout_truncated, stderr_truncated):
        self._write(
            "UPDATE tasks SET status=?, exit_code=?, stdout=?, stderr=?, stdout_truncated=?, stderr_truncated=?"
            " WHERE task_id=?",
            (status, exit_code, stdout, stderr, int(bool(stdout_truncated)), int(bool(stderr_truncated)), task_id),
        )

    def set_task_status(self, task_id, status):
        self._write("UPDATE tasks SET status=? WHERE task_id=?", (status, task_id))

    # transfers
    def create_transfer(self, transfer_id, source, path, target, session):
        now = _now()
        self._write(
            "INSERT INTO transfers(transfer_id, source, path, target, status, session, created_at, updated_at)"
            " VALUES(?,?,?,?,'pending',?,?,?)",
            (transfer_id, source, path, target, session, now, now),
        )

    def transfer(self, transfer_id):
        return self._one("SELECT * FROM transfers WHERE transfer_id=?", (transfer_id,))

    def transfers(self, status=None):
        if status:
            return self._all("SELECT * FROM transfers WHERE status=? ORDER BY created_at", (status,))
        return self._all("SELECT * FROM transfers ORDER BY created_at")

    def set_transfer(self, transfer_id, status, reason=None, sha256=None, size=None):
        self._write(
            "UPDATE transfers SET status=?, reason=?, sha256=?, size=?, updated_at=? WHERE transfer_id=?",
            (status, reason, sha256, size, _now(), transfer_id),
        )


def _now():
    return datetime.now(timezone.utc).timestamp()


# --- audit ------------------------------------------------------------------

class Audit:
    """Structured JSONL audit log. The manager rotates by size; the CLI appends to the same file."""

    def __init__(self, path, rotate=True):
        self.path = path
        self._lock = threading.Lock()
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self._logger = None
        if rotate:
            self._logger = logging.getLogger(f"dsh.audit.{path}")
            self._logger.setLevel(logging.INFO)
            self._logger.propagate = False
            if not self._logger.handlers:
                handler = logging.handlers.RotatingFileHandler(
                    path, maxBytes=10 * 1024 * 1024, backupCount=10
                )
                handler.setFormatter(logging.Formatter("%(message)s"))
                self._logger.addHandler(handler)

    def record(self, event, **fields):
        record = {"ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), "event": event}
        record.update({k: v for k, v in fields.items() if v is not None})
        line = json.dumps(record, sort_keys=True)
        with self._lock:
            if self._logger:
                self._logger.info(line)
            else:
                with open(self.path, "a", encoding="utf-8") as handle:
                    handle.write(line + "\n")
        return record
