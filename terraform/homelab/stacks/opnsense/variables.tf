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
  description = "Proxmox node that hosts the firewall."
  type        = string
}

variable "vm_id" {
  description = "Proxmox VM ID of the new firewall."
  type        = number
}

variable "name" {
  description = "Guest name."
  type        = string
  default     = "opnsense"
}

variable "installer_iso" {
  description = "Installer image volume ID, for example local:iso/<file>.iso. Attached at creation; detach it in the Proxmox UI once the install is done."
  type        = string
}

variable "wan_mac_address" {
  description = "MAC address of the WAN device. Null lets Proxmox generate one; record it here afterwards so the router can keep a reservation for it."
  type        = string
  default     = null
}

variable "lan_mac_address" {
  description = "MAC address of the LAN device. Null lets Proxmox generate one."
  type        = string
  default     = null
}

variable "lan_bridge" {
  description = "Bridge for the LAN device. The device is created disconnected, so no traffic flows until the owner chooses a network design."
  type        = string
  default     = "vmbr0"
}

variable "wan_disconnected" {
  description = "Keep the WAN device's link down. Leave true until the installer has run and the interfaces are assigned: the installer and a fresh install default to a DHCP server on the first device, which would take over the home network."
  type        = bool
  default     = true
}
