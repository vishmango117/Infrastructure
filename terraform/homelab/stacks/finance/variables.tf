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
  description = "Proxmox node that hosts the gameservices guest."
  type        = string
}

variable "vm_id" {
  description = "Proxmox VM ID of the gameservices guest."
  type        = number
}

variable "name" {
  description = "Guest name as recorded on the live VM."
  type        = string
}

variable "mac_address" {
  description = "MAC address of the guest's network device."
  type        = string
}

variable "tags" {
  description = "Tags set on the guest (none on the live VM)."
  type        = list(string)
  default     = []
}

variable "description" {
  description = "Guest description (none on the live VM)."
  type        = string
  default     = null
}

variable "installer_iso" {
  description = "Installer image still attached to the guest, as a volume ID."
  type        = string
}

variable "started" {
  description = "Desired power state (running on the live VM)."
  type        = bool
  default     = true
}
