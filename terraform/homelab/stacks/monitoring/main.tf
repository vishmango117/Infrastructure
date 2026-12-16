# monitoring Role: a new Standard VM cloned from the Golden image on the second node.
# It runs the observability Compose project (Prometheus, blackbox_exporter, the Proxmox VE and PBS
# exporters, Alertmanager and Grafana). See docs/monitoring.md.
#
# Node: the second node, so the monitor does not share a node with coreservices and most service
# guests. A prober on the same host as the services it checks cannot report that host's failure.
# Size: 2 cores / 2048 MB / 32 GB, set explicitly. The `small` Profile has the right CPU and memory
# but its 16 GB disk is too small for 30 days of Prometheus data (about 10-15 GB). The module turns
# ballooning off, so the guest holds 2 GiB on the node at all times; run the memory precheck
# (scripts/pve-memory-precheck.py) before the first apply. k3s-control-01 was stopped to make room.
# The plan adds exactly one guest and changes no other Stack.
module "guest" {
  source = "../../modules/vm-cloudinit"

  node_name      = var.node_name
  vm_id          = var.vm_id
  name           = var.name
  template_vm_id = var.template_vm_id
  cores          = 2
  memory         = 2048
  disk_size      = 32

  mac_address     = var.mac_address
  ipv4_address    = var.ipv4_address
  ipv4_gateway    = var.ipv4_gateway
  ssh_public_keys = var.ssh_public_keys
  dns_servers     = var.dns_servers
  tags            = var.tags
  description     = var.description
}
