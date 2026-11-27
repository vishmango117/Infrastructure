# ai-sandbox-01 Role: the DSH multi-sandbox host, cloned from the Golden image.
# A separate Stack from `ai-sandbox` on purpose: the imported live guest there stays
# untouched until the replacement has passed verification and been approved for retirement.
module "guest" {
  source = "../../modules/vm-cloudinit"

  node_name      = var.node_name
  vm_id          = var.vm_id
  name           = var.name
  template_vm_id = var.template_vm_id

  cores     = var.cores
  memory    = var.memory
  disk_size = var.disk_size

  mac_address     = var.mac_address
  ipv4_address    = var.ipv4_address
  ipv4_gateway    = var.ipv4_gateway
  ssh_public_keys = var.ssh_public_keys
  dns_servers     = var.dns_servers
  tags            = var.tags
  description     = var.description
}
