#!/bin/sh
# One-time macOS Podman machine prerequisites (idempotent; persists across VM restarts):
# 1. Make `host-gateway` and `host.containers.internal` resolve to the Mac. This Podman machine leaves the
#    host-internal IP empty, so `extra_hosts: host-gateway` fails. gvproxy forwards .254 of the VM's default
#    gateway subnet to the Mac's loopback; derive it from the VM route instead of hardcoding it.
# 2. Stop sandboxes reaching the VM itself. Internal networks still give the VM an address on each bridge,
#    so services bound to 0.0.0.0 in the VM (sshd) are reachable from sandboxes. Drop sandbox-subnet traffic
#    to the VM except DNS, which aardvark-dns serves on the bridge address so sandboxes can resolve the proxy.
set -eu
machine="${1:-podman-machine-default}"
podman machine ssh "$machine" -- sudo sh -s <<'EOF'
set -eu
gw=$(ip -4 route show default | awk '{print $3; exit}')
mkdir -p /etc/containers/containers.conf.d
printf '[containers]\nhost_containers_internal_ip = "%s"\n' "${gw%.*}.254" > /etc/containers/containers.conf.d/50-host-gateway.conf

cat > /etc/dsh-sandbox.nft <<'NFT'
table inet dsh_sandbox
delete table inet dsh_sandbox
table inet dsh_sandbox {
  chain input {
    type filter hook input priority -5; policy accept;
    ip saddr 198.18.1.0-198.18.4.255 meta l4proto { tcp, udp } th dport 53 accept
    ip saddr 198.18.1.0-198.18.4.255 drop
  }
}
NFT
cat > /etc/systemd/system/dsh-sandbox-nft.service <<'UNIT'
[Unit]
Description=Block DSH sandbox subnets from reaching the Podman VM (DNS excepted)
After=network-pre.target
[Service]
Type=oneshot
ExecStart=/usr/sbin/nft -f /etc/dsh-sandbox.nft
RemainAfterExit=yes
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now dsh-sandbox-nft.service >/dev/null
systemctl restart dsh-sandbox-nft.service
systemctl restart podman.socket podman.service 2>/dev/null || true
echo "host gateway configured; sandbox-to-VM filter active"
EOF
