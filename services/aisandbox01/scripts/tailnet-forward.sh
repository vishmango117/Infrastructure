#!/bin/sh
# Forwards a host TCP port to a tailnet address, so containers reach a Tailscale service through the
# host's membership instead of running their own Tailscale node.
#
#   TAILNET_TARGET=<strata-tailnet-ip>:47832 LISTEN_PORT=47832 scripts/tailnet-forward.sh
#
# Containers dial host.docker.internal:<LISTEN_PORT>. On macOS this must run under /usr/bin/python3:
# the Application Firewall drops listeners started by other interpreters, which looks like a refusal.
set -eu
: "${TAILNET_TARGET:?set TAILNET_TARGET=host:port}"
LISTEN_ADDR="${LISTEN_ADDR:-0.0.0.0}"
LISTEN_PORT="${LISTEN_PORT:-47832}"
TARGET_HOST="${TAILNET_TARGET%:*}"
TARGET_PORT="${TAILNET_TARGET##*:}"
if [ -z "${PYTHON:-}" ]; then
  if [ -x /usr/bin/python3 ]; then PYTHON=/usr/bin/python3; else PYTHON=python3; fi
fi
exec "$PYTHON" -c '
import socket, sys, threading

listen_addr, listen_port, target_host, target_port = sys.argv[1], int(sys.argv[2]), sys.argv[3], int(sys.argv[4])

def pipe(src, dst):
    try:
        while chunk := src.recv(65536):
            dst.sendall(chunk)
    except OSError:
        pass
    finally:
        for sock in (src, dst):
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

def handle(client):
    try:
        upstream = socket.create_connection((target_host, target_port), timeout=10)
    except OSError:
        client.close()
        return
    threading.Thread(target=pipe, args=(client, upstream), daemon=True).start()
    threading.Thread(target=pipe, args=(upstream, client), daemon=True).start()

server = socket.socket()
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind((listen_addr, listen_port))
server.listen(64)
print(f"tailnet-forward {listen_addr}:{listen_port} -> {target_host}:{target_port}", flush=True)
while True:
    handle(server.accept()[0])
' "$LISTEN_ADDR" "$LISTEN_PORT" "$TARGET_HOST" "$TARGET_PORT"
