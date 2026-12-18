---
tags: [guide, keycloak, sso]
---
# Keycloak

## What it is
Keycloak is the login server for the homelab. A service sends you to Keycloak to sign in; Keycloak sends you back with a signed token. One server serves several services, each in its own **realm** (its own users, clients and roles).

## How it is used here
- One server on `keycloak-01`, one address for everyone: `https://sso.<home domain>` (from the LAN and from the tailnet). Details and runbook: `docs/keycloak.md`.
- Realms: `meridian`, `dataplatform`, `homelab` (and `master` for administering the server).
- A service is a **client** in a realm. A browser app is a *public* client with PKCE; an API that only checks tokens is a *bearer-only* client or a resource server that trusts the realm's issuer.
- A service that cannot speak OIDC sits behind oauth2-proxy (a later change; the list is in the vault note `Keycloak-Service-Onboarding`).

## Everyday commands (on the guest)
```sh
cd /srv/services/keycloak
sudo docker compose ps
sudo docker compose logs --tail 100 -f keycloak
curl -s http://127.0.0.1:9000/health/ready
```

## Add a client (console)
1. Sign in at `https://sso.<home domain>/admin/<realm>/console/` as that realm's administrator.
2. Clients, Create client: OpenID Connect, a client ID, client authentication off for a browser app (on for a server that can keep a secret).
3. Set the valid redirect URIs and web origins to the app's exact host. For a browser app keep PKCE `S256`.
4. In the app, set the issuer to `https://sso.<home domain>/realms/<realm>` and the client ID. A client secret goes in the app's private settings, never in the repository.

## Gotchas
- The issuer in a token is the name Keycloak was started with. Reaching Keycloak by another name (an address, a tailnet name) gives tokens with a different issuer and the app rejects them: always use the `sso` name, also from containers.
- Containers on a client host must resolve the `sso` name through the homelab resolvers.
- Realm files in the repository are only a starting point: a realm that exists is never re-imported.
- Temporary passwords force a change at the first sign-in; administrators must set up a second factor.
- Never change the `sso` name.
