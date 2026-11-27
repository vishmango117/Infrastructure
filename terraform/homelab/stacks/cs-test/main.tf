# cs-test Role: a throwaway CoreServices test guest on the second node, cloned from the
# Golden image template built by stacks/templates-second-node. Sized explicitly rather
# than through a Profile: 32 GB disk instead of the large Profile's 128 GB, because
# this copy carries no media library. Grow it later with pve-qm-resize if needed.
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
