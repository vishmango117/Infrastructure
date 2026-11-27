# k3s-main Role: one control-plane node and two workers, each cloned from the
# Golden image template on its own Proxmox node. Terraform creates the nodes with
# their cloud-init identity only; installing k3s and joining the cluster is the
# Ansible Installation layer, so no join token is handled here.
module "nodes" {
  source   = "../../modules/vm-cloudinit"
  for_each = var.nodes

  node_name       = each.value.node_name
  vm_id           = each.value.vm_id
  name            = each.value.name
  template_vm_id  = each.value.template_vm_id
  cores           = each.value.cores
  memory          = each.value.memory
  disk_size       = each.value.disk_size
  mac_address     = each.value.mac_address
  ipv4_address    = each.value.ipv4_address
  ipv4_gateway    = each.value.ipv4_gateway
  tags            = each.value.tags
  on_boot         = each.value.on_boot
  started         = each.value.started
  agent_enabled   = each.value.agent_enabled
  description     = each.value.description
  ssh_public_keys = var.ssh_public_keys
  dns_servers     = var.dns_servers
}

check "one_control_plane_two_workers" {
  assert {
    condition = (
      length([for n in var.nodes : n if contains(n.tags, "control-plane")]) == 1 &&
      length([for n in var.nodes : n if contains(n.tags, "worker")]) == 2
    )
    error_message = "k3s-main must declare exactly one control-plane node and two workers."
  }
  assert {
    condition     = length(distinct([for n in var.nodes : n.node_name])) >= min(2, length(var.nodes))
    error_message = "k3s nodes must span at least two Proxmox nodes."
  }
}
