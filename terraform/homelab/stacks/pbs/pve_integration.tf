# Stage 2: connect Proxmox VE to PBS and schedule backups. Every resource is off until attach_to_pve = true.
# The API token needs Datastore.Allocate on /storage and Sys.Modify on /, plus VM.Backup on the guests;
# the current audit-only account cannot do this. Create these two objects in the Proxmox GUI instead if the
# Terraform token should stay narrow. Either way the PBS token secret comes from the PBS guest, never from Git.
resource "proxmox_storage_pbs" "pbs" {
  count = var.attach_to_pve ? 1 : 0

  id          = var.pbs_storage_id
  server      = var.pbs_server
  datastore   = var.pbs_datastore
  username    = var.pbs_auth_id
  password    = var.pbs_token_secret
  fingerprint = var.pbs_fingerprint
  content     = ["backup"]
}

resource "proxmox_backup_job" "nightly" {
  count = var.attach_to_pve ? 1 : 0

  id       = "pbs-nightly"
  schedule = var.backup_schedule
  storage  = proxmox_storage_pbs.pbs[0].id
  vmid     = var.backup_vm_ids
  mode     = "snapshot"
  enabled  = true
  # Retention is decided by the PBS prune job, so the Proxmox side keeps everything it sends.
  prune_backups  = { "keep-all" = "1" }
  notes_template = "{{guestname}}"
}
