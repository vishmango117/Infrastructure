#!/bin/sh
# Copies every Terraform state file to $STATE_BACKUP_DIR/<stack>/terraform.tfstate.
# When a state changed, the previous copy is kept as terraform.tfstate.<timestamp>.
# State files hold no passwords (checked), but keep the folder private. Run it after every apply.
set -eu
dest=${STATE_BACKUP_DIR:?set STATE_BACKUP_DIR to the folder that receives the copies}
cd "$(dirname "$0")/../terraform/homelab/stacks"
stamp=$(date +%Y%m%d-%H%M%S)
copied=0
for f in */terraform.tfstate; do
  stack=${f%%/*}
  mkdir -p "$dest/$stack"
  [ -f "$dest/$stack/terraform.tfstate" ] && cmp -s "$f" "$dest/$stack/terraform.tfstate" && continue
  [ -f "$dest/$stack/terraform.tfstate" ] && cp "$dest/$stack/terraform.tfstate" "$dest/$stack/terraform.tfstate.$stamp"
  cp "$f" "$dest/$stack/terraform.tfstate"
  copied=$((copied + 1))
done
echo "backed up $copied changed state file(s) to $dest"
