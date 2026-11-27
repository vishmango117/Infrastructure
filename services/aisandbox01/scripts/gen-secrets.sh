#!/bin/sh
# Creates deployment secrets once. Re-running keeps existing values (idempotent).
# Directory is 0700 and files 0644 (design D6): Compose file secrets keep host ownership and mode,
# so container UID 10001 must be able to read the bind-mounted file; the directory protects them.
set -eu
dir="${SECRETS_DIR:-secrets}"
mkdir -p "$dir"
chmod 700 "$dir"

create() {
  file="$dir/$1"
  if [ -s "$file" ]; then
    echo "kept $1"
  else
    openssl rand -hex 32 >"$file"
    echo "created $1"
  fi
  chmod 644 "$file"
}

create client-token
for n in 1 2 3 4 5; do create "runner-token-sb$n"; done
