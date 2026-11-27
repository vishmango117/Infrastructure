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
  description = "Proxmox node hosting the guest."
  type        = string
}

variable "vm_id" {
  description = "VM ID of the guest."
  type        = number
}

variable "name" {
  description = "Guest name."
  type        = string
}

variable "template_vm_id" {
  description = "Golden image template on this node."
  type        = number
}

variable "cores" {
  description = "CPU cores for the guest."
  type        = number
  default     = 8
}

variable "memory" {
  description = "Memory in MB for the guest. The stack's own limits sum to roughly 11 GB; the owner sized the guest at 8 GB and restarted it to match."
  type        = number
  default     = 8192
}

variable "disk_size" {
  description = "Boot disk size in GB."
  type        = number
  default     = 64
}

variable "mac_address" {
  description = "MAC address for vmbr0. Null lets Proxmox generate one at creation."
  type        = string
  default     = null
  nullable    = true
}

variable "ipv4_address" {
  description = "Static IPv4 address in CIDR form."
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
  default     = ["ai-sandbox"]
}

variable "description" {
  description = "Guest description. Null leaves it unset."
  type        = string
  default     = null
}
