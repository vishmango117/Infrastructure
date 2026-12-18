---
tags: [guide, keycloak, oauth2-proxy, squid]
---
# Keycloak, oauth2-proxy, token-gate and Squid

These four parts sit inside the DSH stack. See [[Guide-DSH]].

## Login chain
```mermaid
flowchart LR
  Browser --> OP["oauth2-proxy :8443"]
  OP --> KC["Keycloak :18081"]
  OP --> TG["token-gate"]
  TG --> DSH
```
- **Keycloak** is the login server. It runs in development mode. Realm `dsh`, user `operator`. Admin user `admin`.
- **oauth2-proxy** guards the web page. It sends you to Keycloak, then forwards the request.
- **token-gate** exchanges DSH's one-time launch token on the server side. The token never enters a browser URL or a log.

## Egress
- **Squid** (`egress-proxy`) is the only way out for sandboxes. It allows only listed destinations and denies loopback, link-local, LAN, VPN, container networks and cloud metadata.
- Change an allowlist: edit `proxy/allow-sb3.txt` or `proxy/allow-sb4.txt`, then restart the proxy.
- Read the log: `podman compose logs egress-proxy`. A denied request returns HTTP 403 with `X-Squid-Error: ERR_ACCESS_DENIED`.

## Gotchas found here
- The Keycloak access token needs an `aud` claim, or the oauth2-proxy callback fails.
- The oauth2-proxy cookie secret is a raw string of exactly 16, 24 or 32 bytes. A base64 value is rejected.
- The token issuer is fixed. The host name you use in the browser must match the configured SSO host.
- Container DNS needs UDP and TCP port 53 allowed from the container networks.

## Central Keycloak
The homelab has one central Keycloak at `https://sso.<home domain>` with the realms `meridian`, `dataplatform` and `homelab`. New services sign in there: see `keycloak.md` and `Guide-Keycloak.md`. DSH keeps its own Keycloak until a separate change moves it.
