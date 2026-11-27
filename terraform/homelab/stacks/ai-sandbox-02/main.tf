# hermes-agent Role: a new Standard VM cloned from the Golden image on its own node.
# Shape: one `module "guest"` on modules/vm-cloudinit, cloned from the node's Golden image.
# Sizing is explicit (4 cores / 8192 MB / 32 GB) rather than a Profile: the owner sized this
# guest for a gateway, dashboard and Docker, so the `medium` Profile (2 cores / 4096 MB) would be too
# small. The plan adds exactly one guest and changes no other Stack.
module "guest" {
  source = "../../modules/vm-cloudinit"

  node_name      = var.node_name
  vm_id          = var.vm_id
  name           = var.name
  template_vm_id = var.template_vm_id

  cores          = 4
  memory         = 8192
  disk_size      = 32

  mac_address     = var.mac_address
  ipv4_address    = var.ipv4_address
  ipv4_gateway    = var.ipv4_gateway
  ssh_public_keys = var.ssh_public_keys
  dns_servers     = var.dns_servers
  tags            = var.tags
  description     = var.description
}
