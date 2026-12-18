variable "pm_endpoint" {
  description = "Proxmox API endpoint, for example https://<node>:8006/."
  type        = string
}

variable "pm_api_token" {
  description = "Proxmox API token in the form <user>@<realm>!<name>=<secret>."
  type        = string
  sensitive   = true
}

variable "pm_insecure" {
  description = "Skip TLS verification (the nodes use self-signed certificates)."
  type        = bool
  default     = true
}

variable "node_name" {
  description = "Proxmox node hosting the Keycloak guest (the second node)."
  type        = string
}

variable "vm_id" {
  description = "VM ID of the Keycloak guest."
  type        = number
}

variable "name" {
  description = "Name of the Keycloak guest."
  type        = string
}

variable "template_vm_id" {
  description = "Ubuntu Golden image template on this node."
  type        = number
}

variable "cores" {
  description = "vCPU cores. Micro-plus tier: 2."
  type        = number
  default     = 2
}

variable "memory" {
  description = "Memory in MB, fixed (no balloon). Micro-plus tier: 2048."
  type        = number
  default     = 2048
}

variable "disk_size" {
  description = "Boot disk size in GB. Micro-plus tier: 16. Disks can grow later, never shrink."
  type        = number
  default     = 16
}

variable "mac_address" {
  description = "Stable MAC address for the guest's vmbr0. Null lets Proxmox generate one; keep it fixed afterwards."
  type        = string
  default     = null
}

variable "ipv4_address" {
  description = "Static IPv4 address with subnet width, for example 198.51.100.201/24."
  type        = string
}

variable "ipv4_gateway" {
  description = "IPv4 gateway for the guest."
  type        = string
}

variable "ssh_public_keys" {
  description = "SSH public keys for the administrator account."
  type        = list(string)
}

variable "dns_servers" {
  description = "DNS resolvers for the guest."
  type        = list(string)
}

variable "tags" {
  description = "Proxmox tags for the guest."
  type        = list(string)
  default     = ["keycloak"]
}

variable "description" {
  description = "Proxmox description for the guest."
  type        = string
  default     = "Central Keycloak identity server (keycloak Role)"
}
