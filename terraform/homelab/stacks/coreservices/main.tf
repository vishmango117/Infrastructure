# coreservices Role: an older-shape Live VM, imported as found. It uses the large
# Profile (4 cores, 128 GB) with the host CPU type and the guest agent on; memory is
# overridden to 4096 MB to match the live guest.
module "coreservices" {
  source = "../../modules/vm-legacy"

  node_name   = var.node_name
  vm_id       = var.vm_id
  name        = var.name
  profile     = "large"
  memory      = 4096
  mac_address = var.mac_address

  cpu_type      = "host"
  agent_enabled = true
  on_boot       = true
  started       = var.started
  tags          = var.tags
  description   = var.description
}
