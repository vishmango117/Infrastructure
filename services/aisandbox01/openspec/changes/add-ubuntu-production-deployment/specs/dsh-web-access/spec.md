# Spec Delta

## Purpose

Exposes the DSH Web UI to the operator's LAN and VPN through single sign-on, so access requires the Keycloak account and the launch-token exchange never has to be handled by hand.

## ADDED Requirements

### Requirement: SSO-only entry
Browsers SHALL reach DSH only through an authenticating reverse proxy backed by the operator's Keycloak realm. A request without a valid SSO session SHALL be redirected to Keycloak and SHALL NOT reach the DSH listener.

#### Scenario: Unauthenticated request is redirected
- **WHEN** a client without an SSO session opens the DSH URL
- **THEN** it is redirected to the Keycloak login page and no DSH content is served

#### Scenario: Authenticated request reaches the UI
- **WHEN** a client with a valid SSO session opens the DSH URL
- **THEN** the DSH web interface loads

#### Scenario: Identity provider unavailable fails closed
- **WHEN** Keycloak is unreachable
- **THEN** the request fails without serving the UI and without falling back to token-only access

### Requirement: No direct DSH listener
The DSH listener SHALL NOT be published on any host interface. It SHALL accept connections only from the proxy services on the internal proxy network.

#### Scenario: No host port for DSH
- **WHEN** listening ports on the host are inspected
- **THEN** no port serves the DSH listener

#### Scenario: Direct connection is refused
- **WHEN** a client on the LAN or VPN connects to the host on the DSH listener's port
- **THEN** the connection is refused

### Requirement: Trusted browser authority
The proxy SHALL forward the browser-facing `Host` unchanged. DSH SHALL be started with `--public-url` and `--trusted-host` for that authority, and requests under any other authority SHALL be refused.

#### Scenario: Configured authority works
- **WHEN** the UI is opened at the configured public URL
- **THEN** requests pass the host fence

#### Scenario: Other authority refused
- **WHEN** a request carries a `Host` that is not the configured authority, the listener address or loopback
- **THEN** DSH refuses it

### Requirement: Automatic token bootstrap
On a browser's first visit, the deployment SHALL complete DSH's launch-token exchange without operator or user handling of the token. The bootstrap endpoint SHALL sit behind the same SSO and SHALL perform the exchange server-side, returning DSH's session cookie to the browser. The token SHALL NOT be placed in a URL, displayed, returned in a body or written to logs.

#### Scenario: First visit reaches the UI without a token
- **WHEN** a user completes SSO and arrives for the first time
- **THEN** they land in the UI without entering or seeing a token

#### Scenario: Token is not logged
- **WHEN** proxy and bootstrap logs for the visit are inspected
- **THEN** the launch token does not appear

#### Scenario: Browser never carries the token
- **WHEN** the browser's navigation history and request URLs are inspected
- **THEN** none carries the token

### Requirement: Session lifetime and invalidation
After the exchange, the browser session SHALL survive DSH restarts and expire at the configured cookie lifetime (30 days by default). It SHALL be invalidated by a reset of the DSH credential store or a change of the browser authority, and the deployment documentation SHALL state both.

#### Scenario: Restart keeps the session
- **WHEN** DSH is restarted and the browser reloads the UI
- **THEN** it stays signed in without another token exchange

#### Scenario: Credential reset requires a new exchange
- **WHEN** the DSH home volume is removed and the stack recreated
- **THEN** the next visit performs a new token exchange

#### Scenario: Cookie is host-only
- **WHEN** the session cookie is inspected
- **THEN** it is bound to the configured public authority and is not shared beyond it

### Requirement: Transport security
The browser-facing leg SHALL serve HTTPS with a certificate the browser trusts, and the DSH listener SHALL serve TLS so its session cookie carries `Secure`. No plain-HTTP listener for the UI SHALL be published. Cookies SHALL be `HttpOnly` and `SameSite=Lax`, which the identity-provider callback requires.

#### Scenario: UI is HTTPS only
- **WHEN** the UI is opened over HTTP on the public host
- **THEN** the request is redirected to HTTPS or refused

#### Scenario: Cookie is Secure
- **WHEN** the session cookie is inspected after the exchange
- **THEN** it carries `Secure`, `HttpOnly` and `SameSite=Lax`

#### Scenario: Local harness limitation is documented
- **WHEN** the local SSO harness in `compose.sso-dev.yaml` is reviewed
- **THEN** it states that it runs plain HTTP because browsers reject cookies from an untrusted certificate, and that TLS belongs to the production profile

### Requirement: Credential confinement
The Keycloak client secret and every TLS private key SHALL live only in the host credentials directory. They SHALL NOT appear in the repository, in images or in any sandbox.

#### Scenario: Repository and images are clean
- **WHEN** the repository, Compose files and built images are searched for the client secret and private keys
- **THEN** none is found

#### Scenario: Sandboxes cannot read them
- **WHEN** each sandbox's environment and filesystem are searched
- **THEN** the client secret and private keys are absent

### Requirement: Documented single-principal limit
The deployment SHALL document that SSO gates access while DSH keeps one owner principal, so sessions are not attributed to individual SSO users.

#### Scenario: Limit is documented
- **WHEN** `docs/operations.md` and `README.md` are reviewed
- **THEN** they state that DSH has a single principal and that SSO does not create per-user DSH accounts
