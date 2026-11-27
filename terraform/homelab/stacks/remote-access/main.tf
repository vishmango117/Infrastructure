# remote-access Role (RustDesk): an older-shape Live VM, hand-built and stopped.
# No guest agent and no start-on-boot are set on the live guest.
module "remote_access" {
  source = "../../modules/vm-legacy"

  node_name   = var.node_name
  vm_id       = var.vm_id
  name        = var.name
  profile     = "medium"
  disk_size   = 16
  mac_address = var.mac_address

  cpu_type      = "host"
  agent_enabled = null
  on_boot       = false
  started       = false
  tags          = var.tags
  description   = var.description
}
