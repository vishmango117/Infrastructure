output "vm_id" {
  description = "Proxmox VM ID."
  value       = proxmox_virtual_environment_vm.this.vm_id
}

output "name" {
  description = "Guest name."
  value       = proxmox_virtual_environment_vm.this.name
}

output "node_name" {
  description = "Hosting node."
  value       = proxmox_virtual_environment_vm.this.node_name
}
