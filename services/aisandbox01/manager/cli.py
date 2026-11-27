"""Operator CLI: transfer approval and sandbox restart.

Run it inside the manager container, e.g.
  $COMPOSE exec sandbox-manager python -m manager.cli transfers list
Host shell access to the manager is the operator's authority; the client API cannot approve
transfers or restart sandboxes.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import posixpath
import sys

from . import common
from .client import RunnerClient


def build(cfg=None):
    cfg = cfg or common.Config()
    registry = common.load_registry(cfg.registry_path)
    store = common.Store(cfg.db_path)
    os.makedirs(cfg.staging_dir, exist_ok=True)
    audit = common.Audit(cfg.audit_path, rotate=False)
    clients = {
        sid: RunnerClient(entry["runner_url"], common.read_token(cfg.runner_token_file(sid)))
        for sid, entry in registry.items()
    }
    return cfg, registry, store, audit, clients


def list_transfers(store, out=print):
    rows = store.transfers()
    if not rows:
        out("no transfers")
        return 0
    for row in rows:
        line = f"{row['transfer_id']}  {row['status']:<9} {row['source']}->{row['target']}  {row['path']}"
        if row["reason"]:
            line += f"  reason={row['reason']}"
        out(line)
    return 0


def approve(cfg, store, clients, audit, transfer_id, out=print):
    row = store.transfer(transfer_id)
    if not row:
        out(f"unknown transfer {transfer_id}")
        return 2
    if row["status"] != "pending":
        out(f"transfer {transfer_id} is {row['status']}; only pending transfers can be approved")
        return 2
    target_path = "inbox/{}/{}".format(transfer_id, posixpath.basename(row["path"]))
    staged = os.path.join(cfg.staging_dir, transfer_id)
    os.makedirs(cfg.staging_dir, exist_ok=True)
    try:
        try:
            data = clients[row["source"]].get_file(row["path"], max_bytes=cfg.max_transfer)
        except common.ApiError as exc:
            reason = {"not_found": "source_missing", "too_large": "too_large"}.get(exc.code, exc.code)
            store.set_transfer(transfer_id, "failed", reason=reason)
            audit.record("transfer_failed", transfer_id=transfer_id, sandbox=row["source"],
                         target=row["target"], session=row["session"], reason=reason, outcome="failed")
            out(f"transfer {transfer_id} failed: {reason}")
            return 1
        digest = hashlib.sha256(data).hexdigest()
        with open(staged, "wb") as handle:
            handle.write(data)
        try:
            clients[row["target"]].put_file(target_path, data)
        except common.ApiError as exc:
            store.set_transfer(transfer_id, "failed", reason=exc.code)
            audit.record("transfer_failed", transfer_id=transfer_id, sandbox=row["source"],
                         target=row["target"], session=row["session"], reason=exc.code, outcome="failed")
            out(f"transfer {transfer_id} failed: {exc.code}")
            return 1
        store.set_transfer(transfer_id, "delivered", sha256=digest, size=len(data))
        audit.record("transfer_delivered", transfer_id=transfer_id, sandbox=row["source"],
                     target=row["target"], path=target_path, sha256=digest, size=len(data),
                     session=row["session"], outcome="delivered")
        out(f"delivered {len(data)} bytes to {row['target']}:{target_path} sha256={digest}")
        return 0
    finally:
        try:
            os.unlink(staged)
        except FileNotFoundError:
            pass


def reject(store, audit, transfer_id, out=print):
    row = store.transfer(transfer_id)
    if not row:
        out(f"unknown transfer {transfer_id}")
        return 2
    if row["status"] != "pending":
        out(f"transfer {transfer_id} is {row['status']}; only pending transfers can be rejected")
        return 2
    store.set_transfer(transfer_id, "rejected")
    audit.record("transfer_rejected", transfer_id=transfer_id, sandbox=row["source"],
                 target=row["target"], session=row["session"], outcome="rejected")
    out(f"rejected transfer {transfer_id}")
    return 0


def restart(registry, clients, audit, sandbox, out=print):
    if sandbox not in registry:
        out(f"unknown sandbox {sandbox}; expected one of {', '.join(registry)}")
        return 2
    try:
        clients[sandbox].shutdown()
    except common.ApiError as exc:
        out(f"restart of {sandbox} failed: {exc.code} ({exc.message})")
        return 1
    audit.record("restart_requested", sandbox=sandbox, session=None, outcome="requested")
    out(f"requested restart of {sandbox}; the restart policy brings the container back with a new boot_id")
    return 0


def main(argv=None, out=print):
    parser = argparse.ArgumentParser(prog="python -m manager.cli",
                                     description="Operator actions for the DSH sandbox deployment")
    sub = parser.add_subparsers(dest="command", required=True)
    transfers = sub.add_parser("transfers", help="inspect and decide file transfers")
    actions = transfers.add_subparsers(dest="action", required=True)
    actions.add_parser("list", help="list transfers with status")
    approve_parser = actions.add_parser("approve", help="deliver a pending transfer")
    approve_parser.add_argument("transfer_id")
    reject_parser = actions.add_parser("reject", help="refuse a pending transfer")
    reject_parser.add_argument("transfer_id")
    restart_parser = sub.add_parser("restart", help="restart one sandbox")
    restart_parser.add_argument("sandbox")
    args = parser.parse_args(argv)

    cfg, registry, store, audit, clients = build()
    if args.command == "transfers":
        if args.action == "list":
            return list_transfers(store, out)
        if args.action == "approve":
            return approve(cfg, store, clients, audit, args.transfer_id, out)
        return reject(store, audit, args.transfer_id, out)
    return restart(registry, clients, audit, args.sandbox, out)


if __name__ == "__main__":
    sys.exit(main())
