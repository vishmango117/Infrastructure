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

variable "cores" {
  description = "CPU cores."
  type        = number
}

variable "memory" {
  description = "Memory in MB."
  type        = number
}

variable "balloon" {
  description = "Balloon minimum in MB. Null leaves ballooning at the provider default."
  type        = number
  default     = null
}

variable "cpu_type" {
  description = "CPU type."
  type        = string
  default     = "host"
}

variable "bios" {
  description = "BIOS type (seabios or ovmf)."
  type        = string
  default     = "seabios"
}

variable "machine" {
  description = "Machine type (pc or q35). Null leaves the Proxmox default."
  type        = string
  default     = null
}

variable "scsi_hardware" {
  description = "SCSI controller model."
  type        = string
  default     = "virtio-scsi-single"
}

variable "os_type" {
  description = "Proxmox OS type (for example l26, win11). Null omits the setting, which Proxmox treats as other."
  type        = string
  nullable    = true
  default     = null
}

variable "agent_enabled" {
  description = "Whether the QEMU guest agent is enabled. Null omits the setting, matching a live guest that has no agent key."
  type        = bool
  nullable    = true
  default     = null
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

variable "boot_order" {
  description = "Boot device order, as recorded on the live guest."
  type        = list(string)
}

variable "disks" {
  description = "Disks managed by Proxmox storage. interface is the bus slot, for example ide0, scsi0."
  type = list(object({
    interface    = string
    datastore_id = string
    size         = number
    iothread     = optional(bool, false)
    ssd          = optional(bool, false)
  }))
}

variable "cdroms" {
  description = "CD-ROM drives. file_id is a volume ID such as local:iso/name.iso."
  type = list(object({
    interface = string
    file_id   = string
  }))
  default = []

  validation {
    condition     = length(var.cdroms) <= 1
    error_message = "The Proxmox provider supports one CD-ROM block per VM. Model the main image here and document any further drives as manual."
  }
}

variable "nic_model" {
  description = "Network device model (virtio or e1000)."
  type        = string
  default     = "virtio"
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

variable "extra_nics" {
  description = "Further network devices after net0, in order (net1, net2, ...). Set disconnected to create a device with its link down."
  type = list(object({
    bridge       = optional(string, "vmbr0")
    model        = optional(string, "virtio")
    mac_address  = optional(string)
    firewall     = optional(bool, false)
    disconnected = optional(bool, false)
  }))
  default = []
}

variable "nic_disconnected" {
  description = "Create the first network device with its link down."
  type        = bool
  default     = false
}
