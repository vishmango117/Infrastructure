variable "node_name" {
  description = "Proxmox node that hosts the guest."
  type        = string
}

variable "vm_id" {
  description = "Proxmox VM ID."
  type        = number
}

variable "name" {
  description = "Guest name."
  type        = string
}

variable "template_vm_id" {
  description = "VM ID of the Golden image template on the same node."
  type        = number
}

variable "profile" {
  description = "Profile name (small, medium, large, memory-heavy). Null when cores, memory and disk_size are all set."
  type        = string
  default     = null
}

variable "cores" {
  description = "Override the Profile's cores."
  type        = number
  default     = null
}

variable "memory" {
  description = "Override the Profile's memory in MB."
  type        = number
  default     = null
}

variable "disk_size" {
  description = "Override the Profile's boot disk size in GB."
  type        = number
  default     = null
}

variable "cpu_type" {
  description = "CPU type."
  type        = string
  default     = "host"
}

variable "agent_enabled" {
  description = "Whether the QEMU guest agent is enabled. Null omits the setting, matching a live guest that has no agent key."
  type        = bool
  nullable    = true
  default     = true
}

variable "on_boot" {
  description = "Start the guest when the node boots."
  type        = bool
  default     = true
}

variable "started" {
  description = "Desired power state."
  type        = bool
  default     = true
}

variable "mac_address" {
  description = "MAC address of the network device. Null lets Proxmox generate one."
  type        = string
  default     = null
}

variable "bridge" {
  description = "Network bridge."
  type        = string
  default     = "vmbr0"
}

variable "nic_firewall" {
  description = "Proxmox firewall flag on the network device."
  type        = bool
  default     = false
}

variable "datastore" {
  description = "Datastore for the cloned disk and the cloud-init drive."
  type        = string
  default     = "local-lvm"
}

variable "admin_user" {
  description = "Admin user created by cloud-init."
  type        = string
  default     = "administrator"
}

variable "ssh_public_keys" {
  description = "Public SSH keys for the admin user. Supply from a gitignored variable file."
  type        = list(string)
}

variable "ipv4_address" {
  description = "Static IPv4 address in CIDR form, or dhcp."
  type        = string
}

variable "ipv4_gateway" {
  description = "IPv4 gateway. Null when ipv4_address is dhcp."
  type        = string
  default     = null
}

variable "dns_servers" {
  description = "DNS servers handed to the guest."
  type        = list(string)
  default     = []
}

variable "tags" {
  description = "Tags to set on the guest."
  type        = list(string)
  default     = []
}

variable "description" {
  description = "Guest description. Null leaves it unset."
  type        = string
  default     = null
}

variable "usb_mappings" {
  description = "Names of Proxmox USB resource mappings to pass through to the guest. Empty adds no USB device."
  type        = list(string)
  default     = []
}
