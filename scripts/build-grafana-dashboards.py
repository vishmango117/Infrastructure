#!/usr/bin/env python3
"""Generate the three Homelab Grafana dashboards as JSON for the compose_services role.

    python3 scripts/build-grafana-dashboards.py

Writes ansible/roles/compose_services/files/observability/grafana/dashboards/*.json.
Edit this script, not the JSON: Grafana is provisioned read-only, so UI edits are not kept.
"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "ansible/roles/compose_services/files/observability/grafana/dashboards"
DS = {"type": "prometheus", "uid": "prometheus"}

STATE_MAP = [{"type": "value", "options": {
    "0": {"text": "DOWN", "color": "red", "index": 0},
    "1": {"text": "UP", "color": "green", "index": 1},
    "2": {"text": "off by design", "color": "#8e8e8e", "index": 2},
    "3": {"text": "UP (expected stopped)", "color": "orange", "index": 3}}}]
PAIR_MAP = [{"type": "value", "options": {
    "0": {"text": "DOWN", "color": "red", "index": 0},
    "1": {"text": "DEGRADED", "color": "orange", "index": 1},
    "2": {"text": "UP", "color": "green", "index": 2}}}]
LINKS = [
    {"title": "Overview", "type": "link", "url": "/d/homelab-overview", "icon": "dashboard"},
    {"title": "By Virtual Machine", "type": "link", "url": "/d/homelab-by-vm", "icon": "dashboard", "keepTime": True},
    {"title": "By Service", "type": "link", "url": "/d/homelab-by-service", "icon": "dashboard", "keepTime": True},
]


class Board:
    def __init__(self):
        self.panels, self.y, self.pid = [], 0, 0

    def add(self, p, w, h, x=0, newline=True):
        self.pid += 1
        p.update({"id": self.pid, "datasource": DS, "gridPos": {"x": x, "y": self.y, "w": w, "h": h}})
        self.panels.append(p)
        if newline:
            self.y += h
        return p

    def row(self, title):
        self.pid += 1
        self.panels.append({"id": self.pid, "type": "row", "title": title, "collapsed": False,
                            "gridPos": {"x": 0, "y": self.y, "w": 24, "h": 1}, "panels": []})
        self.y += 1


def tgt(expr, legend="", instant=False, fmt="time_series", ref="A"):
    return {"refId": ref, "datasource": DS, "expr": expr, "legendFormat": legend, "instant": instant,
            "range": not instant, "format": fmt}


def stat(title, targets, mappings=None, unit=None, text_mode="value_and_name", desc="", thresholds=None, links=None, no_value=None):
    fd = {"mappings": mappings or [], "color": {"mode": "thresholds"},
          "thresholds": {"mode": "absolute", "steps": thresholds or [{"color": "green", "value": None}]}}
    if no_value:
        fd["noValue"] = no_value
    if unit:
        fd["unit"] = unit
    if links:
        fd["links"] = links
    return {"type": "stat", "title": title, "description": desc, "targets": targets,
            "fieldConfig": {"defaults": fd, "overrides": []},
            "options": {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
                        "colorMode": "background", "graphMode": "none", "textMode": text_mode,
                        "justifyMode": "auto", "orientation": "horizontal", "wideLayout": True}}


def ts(title, targets, unit=None, desc="", stack=False, maxv=None, no_value=None):
    fd = {"noValue": no_value or "No data", "custom": {"fillOpacity": 10, "lineWidth": 1, "showPoints": "never",
                     "stacking": {"mode": "normal" if stack else "none"}}}
    if unit:
        fd["unit"] = unit
    if maxv is not None:
        fd["max"] = maxv
        fd["min"] = 0
    return {"type": "timeseries", "title": title, "description": desc, "targets": targets,
            "fieldConfig": {"defaults": fd, "overrides": []},
            "options": {"legend": {"displayMode": "table", "placement": "right", "calcs": ["lastNotNull", "max"]},
                        "tooltip": {"mode": "multi", "sort": "desc"}}}


def bargauge(title, targets, unit=None, desc="", maxv=None, no_value=None):
    fd = {"color": {"mode": "continuous-GrYlRd"}}
    if no_value:
        fd["noValue"] = no_value
    if unit:
        fd["unit"] = unit
    if maxv is not None:
        fd["max"], fd["min"] = maxv, 0
    return {"type": "bargauge", "title": title, "description": desc, "targets": targets,
            "fieldConfig": {"defaults": fd, "overrides": []},
            "options": {"orientation": "horizontal", "displayMode": "gradient", "showUnfilled": True,
                        "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}}}


def table(title, expr, keep, rename, link_field=None, link_url=None, state_field="Value", desc=""):
    overrides = [{"matcher": {"id": "byName", "options": rename.get(state_field, state_field)},
                  "properties": [{"id": "mappings", "value": STATE_MAP},
                                 {"id": "custom.cellOptions", "value": {"type": "color-background"}}]}]
    if link_field:
        overrides.append({"matcher": {"id": "byName", "options": rename.get(link_field, link_field)},
                          "properties": [{"id": "links", "value": [{"title": "Open", "url": link_url}]}]})
    return {"type": "table", "title": title, "description": desc,
            "targets": [tgt(expr, instant=True, fmt="table")],
            "transformations": [
                {"id": "organize", "options": {
                    "excludeByName": {}, "includeByName": {k: True for k in keep},
                    "indexByName": {k: i for i, k in enumerate(keep)}, "renameByName": rename}}],
            "fieldConfig": {"defaults": {"custom": {"align": "auto"}}, "overrides": overrides},
            "options": {"showHeader": True, "sortBy": [{"displayName": rename.get("tier", "tier")}]}}


def var_query(name, label, query, hide=0, include_all=False, multi=False):
    return {"name": name, "label": label, "type": "query", "datasource": DS, "hide": hide,
            "query": {"query": query, "refId": name}, "definition": query, "refresh": 2,
            "includeAll": include_all, "multi": multi, "sort": 1, "current": {}, "options": []}


def dashboard(uid, title, b, variables=None, desc=""):
    return {"uid": uid, "title": title, "description": desc, "tags": ["homelab"], "timezone": "browser",
            "editable": False, "graphTooltip": 1, "refresh": "30s", "schemaVersion": 39, "version": 1,
            "time": {"from": "now-6h", "to": "now"}, "links": LINKS, "panels": b.panels,
            "templating": {"list": variables or []}, "annotations": {"list": []}}


# ---------------------------------------------------------------------------------------------
def overview():
    b = Board()
    b.row("Tier 1: critical")
    b.add(stat("DNS service (resolver pair)", [tgt('homelab:pair_state{pair="dns"}', "DNS", instant=True)],
               PAIR_MAP, desc="Up with both resolvers answering, degraded with one, down with none."), 6, 5, 0, False)
    b.add(stat("Tier 1 health", [tgt('homelab:target_state{tier="1"}', "{{name}}", instant=True)], STATE_MAP,
               links=[{"title": "By service", "url": "/d/homelab-by-service?var-service=${__field.labels.name}"}]),
          18, 5, 6)
    b.row("Proxmox nodes")
    b.add(bargauge("Node CPU", [tgt('pve_cpu_usage_ratio{id=~"node/.*"}', "{{id}}", instant=True)], "percentunit",
                   maxv=1), 8, 6, 0, False)
    b.add(bargauge("Node memory used", [tgt('pve_memory_usage_bytes{id=~"node/.*"} / pve_memory_size_bytes{id=~"node/.*"}',
                                            "{{id}}", instant=True)], "percentunit", maxv=1), 8, 6, 8, False)
    b.add(bargauge("Node storage used", [tgt('pve_disk_usage_bytes{id=~"storage/.*"} / pve_disk_size_bytes{id=~"storage/.*"} > 0',
                                             "{{id}}", instant=True)], "percentunit", maxv=1), 8, 6, 16)
    b.row("Guests: power against expected state")
    b.add(table("Machines", 'homelab:target_state{kind="machine"}', ["name", "vm", "tier", "expect", "Value"],
                {"name": "Machine", "vm": "Guest", "tier": "Tier", "expect": "Expected", "Value": "State"},
                link_field="vm", link_url="/d/homelab-by-vm?var-vm=${__value.raw}"), 12, 10, 0, False)
    b.add(table("Services", 'homelab:target_state{kind="service"}', ["name", "vm", "stack", "tier", "Value"],
                {"name": "Service", "vm": "Guest", "stack": "Stack", "tier": "Tier", "Value": "State"},
                link_field="name", link_url="/d/homelab-by-service?var-service=${__value.raw}"), 12, 10, 12)
    b.row("Top consumers")
    b.add(bargauge("Guest CPU (inside the guest)", [tgt(
        'topk(10, 1 - avg by (vm) (rate(node_cpu_seconds_total{mode="idle"}[5m])))', "{{vm}}", instant=True)],
        "percentunit", maxv=1), 8, 8, 0, False)
    b.add(bargauge("Container CPU (cores)", [tgt(
        'topk(10, sum by (vm, name) (rate(container_cpu_usage_seconds_total[5m])))', "{{vm}} / {{name}}", instant=True)]),
        8, 8, 8, False)
    b.add(bargauge("Container memory", [tgt(
        'topk(10, sum by (vm, name) (container_memory_working_set_bytes))', "{{vm}} / {{name}}", instant=True)], "bytes"),
        8, 8, 16)
    b.row("Monitor itself")
    b.add(stat("Scrape targets down", [tgt('count(up == 0) or vector(0)', "down", instant=True)],
               thresholds=[{"color": "green", "value": None}, {"color": "red", "value": 1}], text_mode="value"),
          6, 4, 0, False)
    b.add(stat("Probes failing (expected up)", [tgt('count(homelab:target_state == 0) or vector(0)', "failing", instant=True)],
               thresholds=[{"color": "green", "value": None}, {"color": "red", "value": 1}], text_mode="value"), 6, 4, 6, False)
    b.add(stat("Guests off by design", [tgt('count(homelab:target_state{kind="machine"} == 2) or vector(0)', "off", instant=True)],
               thresholds=[{"color": "#8e8e8e", "value": None}], text_mode="value"), 6, 4, 12, False)
    b.add(stat("Hypervisor metrics", [tgt('count(up{job=~"pve_.*"} == 1) or vector(0)', "", instant=True)],
               [{"type": "value", "options": {"0": {"text": "not collected (exporter token missing)", "color": "orange"}}},
                {"type": "range", "options": {"from": 1, "to": 99, "result": {"text": "collected", "color": "green"}}}],
               text_mode="value"), 6, 4, 18)
    return dashboard("homelab-overview", "Homelab Overview", b,
                     desc="Landing page: tier 1 first, then nodes, guests, services and top consumers.")


def by_vm():
    b = Board()
    v = [var_query("vm", "Guest", 'label_values({__name__=~"homelab:target_state|homelab:guest_info", vm!=""}, vm)')]
    b.add(stat("Probe", [tgt('homelab:target_state{kind="machine", vm="$vm"}', "", instant=True)], STATE_MAP,
               text_mode="value"), 6, 4, 0, False)
    b.add(stat("In-guest agent", [tgt('count(up{job="node", vm="$vm"} == 1) or vector(0)', "", instant=True)],
               [{"type": "value", "options": {"0": {"text": "No agent installed: hypervisor metrics only", "color": "#8e8e8e"}}},
                {"type": "range", "options": {"from": 1, "to": 9, "result": {"text": "node_exporter", "color": "green"}}}],
               text_mode="value"), 6, 4, 6, False)
    b.add(stat("Proxmox node", [tgt('pve_guest_info{name="$vm"}', "{{node}}", instant=True)], text_mode="name"), 6, 4, 12, False)
    b.add(stat("Uptime", [tgt('time() - node_boot_time_seconds{vm="$vm"}', "", instant=True)], unit="s",
               text_mode="value", no_value="No in-guest agent on this guest"), 6, 4, 18)
    b.row("Hypervisor view (every guest, with or without an agent)")
    j = '* on (id) group_left (name) pve_guest_info{name="$vm"}'
    b.add(ts("CPU (hypervisor)", [tgt(f'pve_cpu_usage_ratio {j}', "cpu")], "percentunit", maxv=1), 8, 7, 0, False)
    b.add(ts("Memory (hypervisor)", [tgt(f'pve_memory_usage_bytes {j}', "used"), tgt(f'pve_memory_size_bytes {j}', "allocated", ref="B")],
             "bytes"), 8, 7, 8, False)
    b.add(ts("Network and disk (hypervisor)", [
        tgt(f'rate(pve_network_receive_bytes[5m]) {j}', "net in"), tgt(f'rate(pve_network_transmit_bytes[5m]) {j}', "net out", ref="B"),
        tgt(f'rate(pve_disk_read_bytes[5m]) {j}', "disk read", ref="C"), tgt(f'rate(pve_disk_write_bytes[5m]) {j}', "disk write", ref="D")],
        "Bps"), 8, 7, 16)
    b.row("Inside the guest (node_exporter)")
    b.add(ts("CPU", [tgt('1 - avg(rate(node_cpu_seconds_total{vm="$vm", mode="idle"}[5m]))', "busy")], "percentunit", maxv=1, no_value="No in-guest agent on this guest"),
          6, 7, 0, False)
    b.add(ts("Memory and swap", [
        tgt('1 - node_memory_MemAvailable_bytes{vm="$vm"} / node_memory_MemTotal_bytes{vm="$vm"}', "memory used"),
        tgt('1 - node_memory_SwapFree_bytes{vm="$vm"} / (node_memory_SwapTotal_bytes{vm="$vm"} > 0)', "swap used", ref="B")],
        "percentunit", maxv=1, no_value="No in-guest agent on this guest"), 6, 7, 6, False)
    b.add(ts("Load", [tgt('node_load1{vm="$vm"}', "1m"), tgt('node_load5{vm="$vm"}', "5m", ref="B")], no_value="No in-guest agent on this guest"), 6, 7, 12, False)
    b.add(ts("Network", [tgt('sum(rate(node_network_receive_bytes_total{vm="$vm", device!~"lo|veth.*|docker.*|br-.*"}[5m]))', "in"),
                         tgt('sum(rate(node_network_transmit_bytes_total{vm="$vm", device!~"lo|veth.*|docker.*|br-.*"}[5m]))', "out", ref="B")],
             "Bps", no_value="No in-guest agent on this guest"), 6, 7, 18)
    b.add(bargauge("Filesystems used", [tgt(
        '1 - node_filesystem_avail_bytes{vm="$vm", fstype!~"tmpfs|overlay|squashfs|nsfs"} / node_filesystem_size_bytes{vm="$vm", fstype!~"tmpfs|overlay|squashfs|nsfs"}',
        "{{mountpoint}}", instant=True)], "percentunit", maxv=1, no_value="No in-guest agent on this guest"), 12, 6, 0, False)
    b.add(stat("Failed systemd units", [tgt('sum(node_systemd_unit_state{vm="$vm", state="failed"}) or (count(up{job="node", vm="$vm"} == 1) * 0)', "", instant=True)],
               thresholds=[{"color": "green", "value": None}, {"color": "red", "value": 1}], text_mode="value",
               no_value="No in-guest agent on this guest"), 12, 6, 12)
    b.row("Containers on this guest (cAdvisor)")
    b.add(ts("Container CPU (cores)", [tgt('sum by (name) (rate(container_cpu_usage_seconds_total{vm="$vm"}[5m]))', "{{name}}")],
             no_value="No containers (not a Docker host, or no cAdvisor)"),
          12, 8, 0, False)
    b.add(ts("Container memory", [tgt('sum by (name) (container_memory_working_set_bytes{vm="$vm"})', "{{name}}")], "bytes", no_value="No containers (not a Docker host, or no cAdvisor)"),
          12, 8, 12)
    b.row("Services on this guest")
    b.add(table("Services", 'homelab:target_state{kind="service", vm="$vm"}', ["name", "stack", "tier", "expect", "Value"],
                {"name": "Service", "stack": "Stack", "tier": "Tier", "expect": "Expected", "Value": "State"},
                link_field="name", link_url="/d/homelab-by-service?var-service=${__value.raw}&${__url_time_range}"), 24, 7, 0)
    return dashboard("homelab-by-vm", "Homelab by Virtual Machine", b, v,
                     desc="One guest or node: hypervisor view, in-guest view, its containers and the services on it.")


def by_service():
    b = Board()
    v = [var_query("service", "Service", 'label_values(homelab:target_state{kind="service"}, name)'),
         var_query("vm", "Host VM", 'label_values(homelab:target_state{kind="service", name="$service"}, vm)', hide=2),
         var_query("stack", "Stack", 'label_values(homelab:target_state{kind="service", name="$service"}, stack)', hide=2)]
    b.add(stat("State", [tgt('homelab:target_state{kind="service", name="$service"}', "", instant=True)], STATE_MAP,
               text_mode="value"), 6, 4, 0, False)
    b.add(stat("Tier", [tgt('homelab:target_state{kind="service", name="$service"}', "tier {{tier}}", instant=True)],
               text_mode="name"), 4, 4, 6, False)
    b.add(stat("Expected", [tgt('homelab:target_state{kind="service", name="$service"}', "{{expect}}", instant=True)],
               text_mode="name"), 4, 4, 10, False)
    b.add(stat("Host VM", [tgt('homelab:target_state{kind="service", name="$service"}', "{{vm}}", instant=True)],
               text_mode="name", links=[{"title": "Open the VM", "url": "/d/homelab-by-vm?var-vm=$vm&${__url_time_range}"}]),
          5, 4, 14, False)
    b.add(stat("Compose stack", [tgt('homelab:target_state{kind="service", name="$service"}', "{{stack}}", instant=True)],
               text_mode="name"), 5, 4, 19)
    b.row("Health")
    b.add({"type": "state-timeline", "title": "Probe history",
           "targets": [tgt('probe_success{name="$service"}', "{{name}}")],
           "fieldConfig": {"defaults": {"mappings": [{"type": "value", "options": {
               "0": {"text": "fail", "color": "red"}, "1": {"text": "ok", "color": "green"}}}],
               "color": {"mode": "thresholds"},
               "thresholds": {"mode": "absolute", "steps": [{"color": "red", "value": None}, {"color": "green", "value": 1}]}},
               "overrides": []},
           "options": {"showValue": "never", "mergeValues": True, "rowHeight": 0.8}}, 16, 5, 0, False)
    b.add(ts("Response time", [tgt('probe_duration_seconds{name="$service"}', "total")], "s"), 8, 5, 16)
    b.row("Compose stack resources (cAdvisor, by container)")
    sel = 'container_label_com_docker_compose_project="$stack", container_label_com_docker_compose_project!=""'
    b.add(ts("CPU (cores)", [tgt(f'sum by (name) (rate(container_cpu_usage_seconds_total{{{sel}}}[5m]))', "{{name}}")], stack=True, no_value="Not a Compose project"),
          8, 8, 0, False)
    b.add(ts("Memory", [tgt(f'sum by (name) (container_memory_working_set_bytes{{{sel}}})', "{{name}}")], "bytes", stack=True, no_value="Not a Compose project"),
          8, 8, 8, False)
    b.add(ts("Restarts (container starts in the last hour)",
             [tgt(f'changes(container_start_time_seconds{{{sel}}}[1h])', "{{name}}")], no_value="Not a Compose project"), 8, 8, 16)
    b.row("Host VM")
    b.add(ts("Host CPU", [tgt('1 - avg(rate(node_cpu_seconds_total{vm="$vm", mode="idle"}[5m]))', "inside the guest"),
                          tgt('pve_cpu_usage_ratio * on (id) group_left (name) pve_guest_info{name="$vm"}', "hypervisor", ref="B")],
             "percentunit", maxv=1), 12, 7, 0, False)
    b.add(ts("Host memory used", [
        tgt('1 - node_memory_MemAvailable_bytes{vm="$vm"} / node_memory_MemTotal_bytes{vm="$vm"}', "inside the guest"),
        tgt('(pve_memory_usage_bytes / pve_memory_size_bytes) * on (id) group_left (name) pve_guest_info{name="$vm"}', "hypervisor", ref="B")],
        "percentunit", maxv=1), 12, 7, 12)
    return dashboard("homelab-by-service", "Homelab by Service", b, v,
                     desc="One service: health history, response time, its Compose stack's containers and its host VM.")


for name, d in [("homelab-overview", overview()), ("homelab-by-vm", by_vm()), ("homelab-by-service", by_service())]:
    (OUT / f"{name}.json").write_text(json.dumps(d, indent=2) + "\n")
    print(f"wrote {name}.json: {len(d['panels'])} panels")
