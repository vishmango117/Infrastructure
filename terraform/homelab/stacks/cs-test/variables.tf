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
  description = "Proxmox node hosting the test guest."
  type        = string
}

variable "vm_id" {
  description = "VM ID of the test guest."
  type        = number
}

variable "name" {
  description = "Name of the test guest."
  type        = string
}

variable "template_vm_id" {
  description = "Golden image template on this node (stacks/templates-second-node)."
  type        = number
}

variable "cores" {
  description = "CPU cores for the test guest."
  type        = number
  default     = 4
}

variable "memory" {
  description = "Memory in MB for the test guest."
  type        = number
  default     = 6144
}

variable "disk_size" {
  description = "Boot disk size in GB. 32 for this test copy; grow with pve-qm-resize later."
  type        = number
  default     = 32
}

variable "mac_address" {
  description = "Stable MAC address for the guest's vmbr0. Generate once, then never change it."
  type        = string
}

variable "ipv4_address" {
  description = "Static IPv4 address in CIDR form, or dhcp."
  type        = string
}

variable "ipv4_gateway" {
  description = "IPv4 gateway."
  type        = string
}

variable "ssh_public_keys" {
  description = "Public SSH keys for the admin user. Supply from a gitignored variable file."
  type        = list(string)
}

variable "dns_servers" {
  description = "DNS servers handed to the guest."
  type        = list(string)
  default     = []
}

variable "tags" {
  description = "Tags to set on the guest."
  type        = list(string)
  default     = ["test"]
}

variable "description" {
  description = "Guest description. Null leaves it unset."
  type        = string
  default     = null
}
