# rakazo-ai-sandbox-03: a new Standard VM cloned from the Golden image on its own node.
# Shape: one `module "guest"` on modules/vm-cloudinit, the same as ai-sandbox-02.
# Sizing is the `medium` Profile (2 cores / 4096 MB / 32 GB): upstream Rakazo documents
# 2 vCPUs and 4 GB as a server size (API, worker, Postgres and browser-capable bot computers),
# and the `small` Profile (1 core / 2048 MB) is below it. The plan adds exactly one guest.
module "guest" {
  source = "../../modules/vm-cloudinit"

  node_name      = var.node_name
  vm_id          = var.vm_id
  name           = var.name
  template_vm_id = var.template_vm_id
  profile        = "medium"

  mac_address     = var.mac_address
  ipv4_address    = var.ipv4_address
  ipv4_gateway    = var.ipv4_gateway
  ssh_public_keys = var.ssh_public_keys
  dns_servers     = var.dns_servers
  tags            = var.tags
  description     = var.description
}
