# gameservices Role: an older-shape Live VM, imported as found.
# It does not start on boot and is stopped today; this Stack records both.
module "gameservices" {
  source = "../../modules/vm-legacy"

  node_name   = var.node_name
  vm_id       = var.vm_id
  name        = var.name
  profile     = "memory-heavy"
  mac_address = var.mac_address

  cpu_type      = "host"
  agent_enabled = true
  on_boot       = false
  started       = false
  tags          = var.tags
  description   = var.description
}
