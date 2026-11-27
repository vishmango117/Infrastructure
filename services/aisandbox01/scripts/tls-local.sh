#!/bin/sh
# Dev-only self-signed TLS material for the local SSO harness (production uses real certificates).
# Usage: scripts/tls-local.sh   -> secrets/tls/local.crt + local.key (SAN: localhost, dsh, 127.0.0.1)
set -eu
dir="${TLS_DIR:-secrets/tls}"
mkdir -p "$dir"
if [ -s "$dir/local.crt" ] && [ -s "$dir/local.key" ]; then
  echo "kept $dir/local.crt"
  exit 0
fi
conf="$(mktemp)"
trap 'rm -f "$conf"' EXIT
cat >"$conf" <<'CONF'
[req]
distinguished_name = dn
x509_extensions = v3
prompt = no
[dn]
CN = localhost
[v3]
subjectAltName = DNS:localhost, DNS:dsh, IP:127.0.0.1
basicConstraints = CA:FALSE
keyUsage = digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
CONF
openssl req -x509 -newkey rsa:2048 -nodes -days 30 -config "$conf" \
  -keyout "$dir/local.key" -out "$dir/local.crt" >/dev/null 2>&1
chmod 600 "$dir/local.key"
chmod 644 "$dir/local.crt"
echo "created $dir/local.crt (self-signed, dev only)"
