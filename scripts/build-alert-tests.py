#!/usr/bin/env python3
"""Generate ansible/roles/compose_services/files/observability/tests/alerts_test.yml (promtool unit tests for alerts.yml)."""
import yaml
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "ansible/roles/compose_services/files/observability/tests/alerts_test.yml"


def lab(**kw):
    return "{" + ", ".join(f'{k}="{v}"' for k, v in kw.items() if v != "") + "}"


def probe(kind, name, expect, tier, vm, values, stack="", pair="", check="http", node="pve"):
    return {"series": "probe_success" + lab(name=name, kind=kind, expect=expect, tier=tier, vm=vm, stack=stack,
                                              pair=pair, check=check, node=node), "values": values}


RULES = yaml.safe_load((OUT.parents[1] / "rules" / "alerts.yml").read_text())["groups"]
RULES = [r for g in RULES for r in g["rules"]]


def render(text, labels):
    import re
    return re.sub(r"\{\{ \$labels\.(\w+) \}\}", lambda m: labels.get(m.group(1), ""), text)


def exp(alertname, tier, **labels):
    d = {"alertname": alertname, "tier": str(tier)}
    d.update({k: v for k, v in labels.items() if v != ""})
    rule = next(r for r in RULES if r["alert"] == alertname and r["labels"]["tier"] == str(tier))
    # `id` and other labels are in d already; annotations use the series labels
    ann = {k: render(v, d) for k, v in rule["annotations"].items()}
    return {"exp_labels": d, "exp_annotations": ann}


tests = []


def t(name, input_series, checks, interval="1m"):
    tests.append({"interval": interval, "input_series": input_series,
                  "alert_rule_test": [{"eval_time": e, "alertname": a, "exp_alerts": x} for e, a, x in checks]})


svc = lambda n, tier, vals, **k: probe("service", n, "up", tier, k.pop("vm", "Rocinante-MediaServices"), vals, **k)
S2 = dict(name="immich", kind="service", expect="up", vm="Rocinante-MediaServices", stack="immich", check="http", node="pve")

# Tier waits: 1 minute, 5 minutes, 15 minutes.
t("tier 2 service waits 5 minutes", [svc("immich", 2, "0x30", stack="immich")],
  [("4m", "ServiceDown", []), ("6m", "ServiceDown", [exp("ServiceDown", 2, **S2)])])
t("tier 3 service waits 15 minutes", [svc("immich", 3, "0x30", stack="immich")],
  [("14m", "ServiceDown", []), ("16m", "ServiceDown", [exp("ServiceDown", 3, **S2)])])
t("tier 1 service waits 1 minute", [svc("nas-smb", 1, "0x10", vm="BarbPiccola-NAS", check="tcp")],
  [("30s", "ServiceDown", []), ("2m", "ServiceDown", [exp("ServiceDown", 1, name="nas-smb", kind="service", expect="up",
                                                              vm="BarbPiccola-NAS", check="tcp", node="pve")])])
# Stopped by design stays quiet; a stopped guest that answers is reported at tier 3.
t("stopped by design is quiet", [probe("machine", "w11", "stopped", 3, "W11", "0x40", check="icmp")],
  [("30m", "MachineDown", []), ("30m", "ExpectedStateMismatch", [])])
t("stopped guest that answers", [probe("machine", "barkeith", "stopped", 3, "Barkeith-DataPlatform", "1x40", check="icmp", node="mcrnpve")],
  [("10m", "ExpectedStateMismatch", []), ("17m", "ExpectedStateMismatch",
   [exp("ExpectedStateMismatch", 3, name="barkeith", kind="machine", expect="stopped", vm="Barkeith-DataPlatform", check="icmp", node="mcrnpve")])])
# DNS pair.
dns = lambda n, v: probe("service", n, "up", 2, n.upper(), v, stack="routing_dns", pair="dns", check="dns")
t("one resolver down", [dns("dns-01", "0x30"), dns("dns-02", "1x30")],
  [("7m", "ServiceDown", [exp("ServiceDown", 2, name="dns-01", kind="service", expect="up", vm="DNS-01", stack="routing_dns", pair="dns", check="dns", node="pve")]),
   ("7m", "DnsServiceDown", [])])
t("both resolvers down", [dns("dns-01", "0x30"), dns("dns-02", "0x30")],
  [("2m", "DnsServiceDown", [exp("DnsServiceDown", 1, pair="dns")])])
# Nodes and machines.
t("node down", [probe("machine", "pve", "up", 1, "pve", "0x10", check="icmp")],
  [("2m", "NodeDown", [exp("NodeDown", 1, name="pve", kind="machine", expect="up", vm="pve", check="icmp", node="pve")]), ("2m", "MachineDown", [])])
t("machine down tier 2", [probe("machine", "dns-01", "up", 2, "DNS-01", "0x30", check="icmp")],
  [("6m", "MachineDown", [exp("MachineDown", 2, name="dns-01", kind="machine", expect="up", vm="DNS-01", check="icmp", node="pve")])])
# Capacity and backups.
t("node memory low", [{"series": 'pve_memory_size_bytes{id="node/pve"}', "values": "16777216000x30"},
                      {"series": 'pve_memory_usage_bytes{id="node/pve"}', "values": "16000000000x30"}],
  [("10m", "NodeMemoryLow", []), ("16m", "NodeMemoryLow", [exp("NodeMemoryLow", 2, id="node/pve")])])
t("guest swap in use", [{"series": 'node_memory_SwapTotal_bytes{vm="ai-sandbox-01"}', "values": "8589934592x30"},
                        {"series": 'node_memory_SwapFree_bytes{vm="ai-sandbox-01"}', "values": "1000000000x30"}],
  [("16m", "GuestSwapInUse", [exp("GuestSwapInUse", 2, vm="ai-sandbox-01")])])
fs = lambda used: [{"series": 'node_filesystem_size_bytes{vm="DNS-01", mountpoint="/", fstype="ext4"}', "values": "100x40"},
                   {"series": 'node_filesystem_avail_bytes{vm="DNS-01", mountpoint="/", fstype="ext4"}', "values": f"{100 - used}x40"}]
fl = dict(vm="DNS-01", mountpoint="/", fstype="ext4")
t("filesystem 90 percent", fs(90), [("16m", "FilesystemAlmostFull", [exp("FilesystemAlmostFull", 2, **fl)])])
t("filesystem 97 percent", fs(97), [("6m", "FilesystemAlmostFull", [exp("FilesystemAlmostFull", 1, **fl)]),
                                    ("16m", "FilesystemAlmostFull", [exp("FilesystemAlmostFull", 1, **fl), exp("FilesystemAlmostFull", 2, **fl)])])
t("backup too old", [{"series": 'pbs_snapshot_vm_last_timestamp{vm_id="119", datastore="idrive-s3"}', "values": "0x400"},
                     {"series": 'pbs_snapshot_vm_last_timestamp{vm_id="120", datastore="idrive-s3"}', "values": "0+300x400"}],
  [("27h", "BackupTooOld", [exp("BackupTooOld", 2, vm_id="119")])], interval="5m")
t("heartbeat always fires", [], [("1m", "Heartbeat", [exp("Heartbeat", "heartbeat")])])

doc = {"rule_files": ["/c/rules/homelab.rules.yml", "/c/rules/alerts.yml"], "evaluation_interval": "1m", "tests": tests}
header = ("# promtool unit tests for alerts.yml (homelab-alerting-responder task 2.3). Generated by scripts/build-alert-tests.py.\n"
          "# Run on monitoring-01:\n"
          "#   cd /srv/services/observability && sudo docker run --rm -v \"$PWD/config:/c:ro\" -v \"$PWD/tests:/t:ro\" \\\n"
          "#     --entrypoint promtool prom/prometheus:v3.17.0 test rules /t/alerts_test.yml\n")
OUT.write_text(header + yaml.safe_dump(doc, sort_keys=False, width=200))
print("wrote", OUT.name, len(tests), "tests")
