"""Integration helpers for the manager suite.

Loads the shared foundation harness (tests/harness.py) explicitly by path so both suites share one
Compose/env-file convention without depending on pytest's conftest module names.
"""
import importlib.util
import json
import os
import pathlib
import subprocess
import time

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("dsh_foundation_harness", HERE.parent / "harness.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

ROOT = base.ROOT
COMPOSE = base.COMPOSE
RUNTIME = base.RUNTIME
SANDBOXES = base.SANDBOXES
compose = base.compose
inspect = base.inspect
sh = base.sh
exec_in = base.exec_in

MANAGER = "sandbox-manager"
NETWORK = "dsh_net-control"
URL = "http://sandbox-manager:8600"
CURL = "docker.io/curlimages/curl:8.23.0@sha256:3fb7e13e5d179a845c97d78204f3f1064d1907037f26a3ebf91710571151fd93"


CLIENT = "dsh-test-client"
# The deployment may keep secrets outside the checkout (SECRETS_DIR).
SECRETS_DIR = pathlib.Path(os.environ.get("SECRETS_DIR", str(ROOT / "secrets")))


def ensure_client(timeout=300):
    """One long-lived curl container on net-control: a real network peer without per-request churn."""
    existing = base._run([RUNTIME, "container", "exists", CLIENT],
                         capture_output=True, text=True, timeout=120).returncode == 0
    if existing:
        state = base._run([RUNTIME, "inspect", CLIENT, "--format", "{{.State.Running}}"],
                          capture_output=True, text=True, timeout=120).stdout.strip()
        if state == "true":
            return
        base._run([RUNTIME, "rm", "-f", CLIENT], capture_output=True, text=True, timeout=120)
    base._run(
        [RUNTIME, "run", "-d", "--name", CLIENT, "--network", NETWORK,
         "-v", f"{SECRETS_DIR / 'client-token'}:/secrets/client-token:ro", CURL, "sh", "-c", "sleep infinity"],
        capture_output=True, text=True, timeout=timeout,
    )


def _run(script, stdin="", binary=False, timeout=300):
    ensure_client()
    payload = stdin.encode() if (isinstance(stdin, str) and binary) else stdin
    return base._run(
        [RUNTIME, "exec", "-i", CLIENT, "sh", "-c", script],
        input=payload, capture_output=True, text=not binary, timeout=timeout,
    )


def api(method, path, body=None, token=True, session=None, binary=False):
    """Returns (http_status, body); body is text unless binary=True."""
    parts = [f'code=$(curl -sS -m 60 -X {method} -o /tmp/body -w "%{{http_code}}"']
    if token:
        parts.append('-H "Authorization: Bearer $(cat /secrets/client-token)"')
    if session:
        parts.append(f'-H "X-DSH-Session: {session}"')
    if body is not None:
        parts.append("-H 'Content-Type: application/json' --data-binary @-")
    parts.append(f"'{URL}{path}')")
    script = " ".join(parts) + '\nprintf "%s\\n" "$code"\ncat /tmp/body'
    result = _run(script, "" if body is None else json.dumps(body), binary=binary)
    if binary:
        head, _, payload = result.stdout.partition(b"\n")
        return int(head), payload
    head, _, payload = result.stdout.partition("\n")
    return int(head), payload


def api_json(method, path, body=None, **kwargs):
    status, payload = api(method, path, body, **kwargs)
    return status, (json.loads(payload) if payload.strip() else None)


def dispatch(sandbox, argv, session=None, **options):
    body = {"argv": argv, **options}
    return api_json("POST", f"/v1/sandboxes/{sandbox}/tasks", body, session=session)


def poll_task(task_id, limit=120):
    """One container polls until the task leaves 'running'; returns the final payload."""
    script = f'''
for _ in $(seq 1 {limit}); do
  body=$(curl -sS -m 10 -H "Authorization: Bearer $(cat /secrets/client-token)" '{URL}/v1/tasks/{task_id}')
  case "$body" in
    *'"status":"running"'*) sleep 1 ;;
    *) printf '%s' "$body"; exit 0 ;;
  esac
done
printf '%s' "$body"
exit 1
'''
    result = _run(script)
    assert result.returncode == 0, f"task {task_id} did not settle: {result.stdout} {result.stderr}"
    return json.loads(result.stdout)


def cli(*args, env=None, check=False):
    extra = []
    for key, value in (env or {}).items():
        extra += ["-e", f"{key}={value}"]
    return compose("exec", "-T", *extra, MANAGER, "python", "-m", "manager.cli", *args, check=check)


def restart_manager():
    """Restart the manager process: it re-reads the registry and reopens its state at startup."""
    compose("restart", MANAGER)
    wait_manager()


def audit_records():
    out = compose("exec", "-T", MANAGER, "cat", "/logs/audit.jsonl").stdout
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def write_file(sandbox, rel, text):
    """Write exact bytes into a sandbox workspace (no shell escaping)."""
    script = (
        "import json,os,sys\n"
        "path=sys.argv[1]\n"
        "os.makedirs(os.path.dirname(path) or '.', exist_ok=True)\n"
        "open(path,'wb').write(json.load(sys.stdin).encode())\n"
    )
    result = exec_in(sandbox, ["python3", "-c", script, rel], input=json.dumps(text))
    assert result.returncode == 0, result.stderr
    return result


def read_file(sandbox, rel):
    return compose("exec", "-T", sandbox, "cat", rel).stdout


def file_sha256(sandbox, rel):
    script = "import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())"
    return compose("exec", "-T", sandbox, "python3", "-c", script, rel).stdout.strip()


def workspace_files(sandbox, subdir):
    out = compose("exec", "-T", sandbox, "sh", "-c", f"find {subdir} -type f 2>/dev/null || true").stdout
    return [line for line in out.splitlines() if line.strip()]


def processes_matching(sandbox, needle):
    script = ("import glob, os\n"
              "me = {os.getpid(), os.getppid()}\n"
              "hits = []\n"
              "for path in glob.glob('/proc/[0-9]*/cmdline'):\n"
              "    try: cmd = open(path, 'rb').read().replace(b'\\0', b' ').decode(errors='replace')\n"
              "    except OSError: continue\n"
              "    if int(path.split('/')[2]) in me: continue\n"
              "    if %r in cmd: hits.append(cmd.strip())\n"
              "print(len(hits))\n" % needle)
    return int(compose("exec", "-T", sandbox, "python3", "-c", script).stdout.strip() or 0)


def staging_files():
    out = compose("exec", "-T", MANAGER, "sh", "-c", "ls -A /state/staging 2>/dev/null || true").stdout
    return [line for line in out.splitlines() if line.strip()]


def wait_sandbox_healthy(sandbox, timeout=120):
    """Block until the manager reports the sandbox healthy; returns the sandbox payload."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            status, payload = api_json("GET", f"/v1/sandboxes/{sandbox}")
            if status == 200 and payload["healthy"]:
                return payload
        except (subprocess.SubprocessError, ValueError, KeyError):
            pass
        time.sleep(2)
    raise AssertionError(f"{sandbox} did not become healthy")


def wait_manager(timeout=180):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if api("GET", "/healthz", token=False)[0] == 200:
                return
        except (subprocess.SubprocessError, ValueError):
            pass
        time.sleep(2)
    raise AssertionError("manager did not become healthy")


def ensure_stack():
    """Reconcile the stack only when it is not already fully healthy (compose calls are expensive)."""
    try:
        status, data = api_json("GET", "/v1/sandboxes")
        if status == 200 and all(s["healthy"] for s in data):
            return
    except (subprocess.SubprocessError, ValueError, KeyError):
        pass
    compose("up", "-d")


def recreate_manager(**environment):
    """Recreate the manager container, optionally overriding env values (e.g. MAX_TRANSFER_BYTES).

    The Podman API on a busy machine can fail a compose call with "error during connect: EOF";
    retry before treating it as a real failure.
    """
    import os
    env = {**os.environ, **{key: str(value) for key, value in environment.items()}}
    last = None
    for attempt in range(3):
        result = subprocess.run(
            [*COMPOSE, "--env-file", base.ENV_FILE, "up", "-d", "--force-recreate", MANAGER],
            cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
            capture_output=True, text=True, timeout=900,
        )
        if result.returncode == 0:
            return wait_manager()
        last = result
        time.sleep(10 * (attempt + 1))
    raise AssertionError(f"could not recreate the manager: {last.stdout}\n{last.stderr}")
