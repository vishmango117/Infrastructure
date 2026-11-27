# Proposal

## Why

DSH must dispatch work to an explicitly chosen sandbox without ever holding container-runtime (Docker/Podman) control. Handoff §4.4 and Phase 3 call for a small manager with a fixed SB1–SB4 registry and a narrow API, plus a controlled file-transfer path in place of a shared read/write exchange directory. This change builds both and makes them testable with a plain HTTP client before any DSH integration exists.

Change 2 of 5. It depends on `add-sandbox-foundation`.

## What Changes

- Add an in-sandbox **runner** to every sandbox. It is a small authenticated HTTP service that executes tasks confined to `/workspace` and replaces the idle init process.
- Add a **sandbox manager** service on a new internal `net-control` network that is also attached to each sandbox network. It:
  - recognises only SB1–SB4;
  - rejects unknown IDs;
  - checks health before every dispatch;
  - binds each task to one sandbox for its whole life;
  - enforces per-sandbox command policy (allowlist mode is used by SB4 in change 4);
  - returns results;
  - serves bounded file reads from a sandbox workspace.
- The manager holds **no container-runtime socket**. Restart is done by asking the runner to exit; the restart policy brings the sandbox back.
- Add **controlled file exchange**: a transfer between sandboxes is created as a pending request and runs only after an operator approves it through the manager's operator CLI. Delivered files land in the target's `/workspace/inbox/<transfer-id>/`.
- Add a structured, rotated **audit log** recording every dispatch, result, rejection, access denial, transfer and restart.
- Add a `client` bearer token (for DSH in change 3) and per-sandbox runner tokens, supplied as Compose secrets. Operator actions (approve/reject transfers, restart) are available only through the CLI inside the manager container, never through the HTTP API.
- Extend the pytest acceptance suite with manager and exchange tests, run on macOS Podman.

## Capabilities

### New Capabilities

- `sandbox-manager`: Fixed-registry dispatch API. Covers sandbox listing and health, task submission, status, cancellation and results; per-sandbox command policy; bounded file retrieval; operator restart; audit logging.
- `sandbox-file-exchange`: Operator-approved file transfer between sandboxes, delivery location, and retention of staged data.

### Modified Capabilities

None. `sandbox-environments` and `sandbox-egress` are still pending in change 1. This change only adds the `net-control` network and the runner process; it does not change their requirements.

## Impact

- New: `manager/` (stdlib Python package containing the manager, runner and operator CLI), `images/manager/Containerfile`, `secrets/` (git-ignored, generated locally), and additions to `compose.yaml` and `tests/manager/`.
- The sandbox image gains the runner as its default command.
- The manager's HTTP API becomes the contract that change 3's DSH plugin consumes.
