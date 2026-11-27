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

variable "balloon" {
  description = "Override the Profile's balloon minimum in MB. Null leaves ballooning at the provider default."
  type        = number
  default     = null
}

variable "disk_size" {
  description = "Override the Profile's boot disk size in GB."
  type        = number
  default     = null
}

variable "cpu_type" {
  description = "CPU type as recorded on the live guest."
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
  default     = true
}

variable "disk_datastore" {
  description = "Datastore of the boot disk."
  type        = string
  default     = "local-lvm"
}

variable "disk_iothread" {
  description = "I/O thread on the boot disk."
  type        = bool
  default     = true
}

variable "os_type" {
  description = "Proxmox OS type."
  type        = string
  default     = "l26"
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

variable "installer_iso" {
  description = "Installer image file ID to attach as a CD-ROM (for example local:iso/name.iso). Null attaches nothing."
  type        = string
  default     = null
}

variable "boot_order" {
  description = "Boot device order, as recorded on the live guest."
  type        = list(string)
  default     = ["scsi0", "net0"]
}

variable "startup" {
  description = "Start order settings. Null leaves the setting unset, matching a live guest that has none."
  type = object({
    order      = number
    up_delay   = optional(number, -1)
    down_delay = optional(number, -1)
  })
  default  = null
  nullable = true
}
