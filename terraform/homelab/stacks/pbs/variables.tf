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
  description = "Proxmox node hosting the PBS guest. This is the node the external drive is plugged into."
  type        = string
}

variable "vm_id" {
  description = "VM ID of the PBS guest."
  type        = number
}

variable "name" {
  description = "Name of the PBS guest."
  type        = string
  default     = "pbs-01"
}

variable "template_vm_id" {
  description = "Debian template on this node (from the templates-debian Stack)."
  type        = number
}

variable "cores" {
  description = "vCPU cores."
  type        = number
  default     = 2
}

variable "memory" {
  description = "Memory in MB. Fixed: the module disables ballooning."
  type        = number
  default     = 4096
}

variable "disk_size" {
  description = "Boot disk size in GB. The datastore is on the external drive, not here."
  type        = number
  default     = 32
}

variable "usb_mapping" {
  description = "Name of the Proxmox USB resource mapping for the 4 TB drive. Null leaves the guest without the drive, for a dry run."
  type        = string
  default     = null
}

variable "mac_address" {
  description = "Stable MAC address for the guest's vmbr0. Generate once, then never change it."
  type        = string
}

variable "ipv4_address" {
  description = "Static IPv4 address with subnet width, for example 198.51.100.210/24."
  type        = string
}

variable "ipv4_gateway" {
  description = "IPv4 gateway for the guest."
  type        = string
}

variable "ssh_public_keys" {
  description = "SSH public keys for the administrator account. Use one key only; Proxmox rejects two."
  type        = list(string)
}

variable "dns_servers" {
  description = "DNS resolvers for the guest."
  type        = list(string)
}

variable "tags" {
  description = "Proxmox tags for the guest."
  type        = list(string)
  default     = ["pbs", "backup"]
}

variable "description" {
  description = "Proxmox description for the guest."
  type        = string
  default     = "Proxmox Backup Server (pbs Role)"
}

# ---- Stage 2: connect Proxmox VE to the finished PBS. Off by default. ----
variable "attach_to_pve" {
  description = "Create the PBS storage entry and the nightly backup job. Set true only after Ansible has built PBS and you hold its token."
  type        = bool
  default     = false
}

variable "pbs_storage_id" {
  description = "Storage ID that Proxmox VE shows for the PBS datastore."
  type        = string
  default     = "PBS-External"
}

variable "pbs_server" {
  description = "PBS address (the guest's LAN address)."
  type        = string
  default     = null
}

variable "pbs_datastore" {
  description = "PBS datastore name."
  type        = string
  default     = "external4tb"
}

variable "pbs_auth_id" {
  description = "PBS API token ID, for example pve-backup@pbs!pve."
  type        = string
  default     = null
}

variable "pbs_token_secret" {
  description = "PBS API token secret, from /root on the PBS guest. Supply from the gitignored terraform.tfvars."
  type        = string
  default     = null
  sensitive   = true
}

variable "pbs_fingerprint" {
  description = "SHA-256 fingerprint of the PBS certificate, printed by the Ansible role."
  type        = string
  default     = null
}

variable "backup_vm_ids" {
  description = "VM IDs the nightly job protects. Start with the protected guests, then widen."
  type        = list(string)
  default     = []
}

variable "backup_schedule" {
  description = "Backup schedule in Proxmox calendar syntax."
  type        = string
  default     = "02:30"
}
