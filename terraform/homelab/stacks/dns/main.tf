# dns Role: two micro cloud-init guests, one per node, cloned from the Golden image.
# This stack replaces the imported Pi-hole pair in place. The plan destroys two guests and creates two.
# DNS is down while the new pair clones and boots.
module "nodes" {
  source   = "../../modules/vm-cloudinit"
  for_each = var.nodes

  node_name       = each.value.node_name
  vm_id           = each.value.vm_id
  name            = each.value.name
  template_vm_id  = each.value.template_vm_id
  profile         = "small"
  mac_address     = each.value.mac_address
  ipv4_address    = each.value.ipv4_address
  ipv4_gateway    = each.value.ipv4_gateway
  tags            = each.value.tags
  description     = each.value.description
  ssh_public_keys = var.ssh_public_keys
  dns_servers     = var.dns_servers
}
