# Spec Delta

## Purpose

Defines the full deployment of the central Keycloak server for the Homelab: the guest on the second Proxmox node, the containers on it, access from the LAN and the tailnet, the single name `sso.homelab.mangolabs.co` with its DNS record and certificate, and the realms for Meridian and the Data Platform. Requirements are grouped in that order.

## ADDED Requirements

### Requirement: Keycloak guest on the second node
The Homelab SHALL run one guest named `keycloak-01` on the Proxmox node `mcrnpve`, cloned from that node's Ubuntu Golden image template, with the Role name `keycloak` and its own Terraform Stack.

#### Scenario: Guest placement
- **WHEN** the Stack is applied
- **THEN** exactly one new guest named `keycloak-01` exists on `mcrnpve`
- **AND** it is started on boot with the guest agent enabled

### Requirement: Explicit small sizing
The guest SHALL be created with 2 vCPU, 2048 MB of memory with ballooning off, and a 16 GB boot disk, set as explicit values and not through the `small` Profile.

#### Scenario: Sizing in the plan
- **WHEN** the plan is read before apply
- **THEN** it shows 2 cores, 2048 MB memory and a 16 GB boot disk for the guest

### Requirement: Additive, drift-free creation
Creating the guest SHALL add one guest and change no other guest, Stack or Proxmox setting, and a second plan after apply SHALL report no changes.

#### Scenario: First plan
- **WHEN** `terraform plan` runs on the new Stack
- **THEN** it reports one resource group to add, zero to change and zero to destroy

#### Scenario: Plan after apply
- **WHEN** `terraform plan -detailed-exitcode` runs after the apply
- **THEN** it exits with code 0

### Requirement: Identity from gitignored inputs
Committed files SHALL hold placeholders only for the VM ID, MAC address, IP address, gateway, template ID and SSH public key; the real values SHALL live in a gitignored `terraform.tfvars`.

#### Scenario: Secret scan of the Stack
- **WHEN** the Stack directory is searched for private address ranges and key material
- **THEN** only documentation-range placeholders and variable names are found

### Requirement: Memory headroom is recorded
Before the guest is created the node's free memory, swap in use and running guests' allocated memory SHALL be read and written to the Status-Log note, and again after the guest has booted. The owner has accepted swapping on the node, so a low figure SHALL NOT stop the apply, but the apply SHALL stop if a running guest on the node has been killed for lack of memory.

#### Scenario: Low free memory
- **WHEN** the node reports less free memory than 3 GiB at the time of apply
- **THEN** the figures are recorded and the apply continues under the owner's decision to accept swap

#### Scenario: Out-of-memory kill
- **WHEN** a guest on the node is found stopped by an out-of-memory kill after the Keycloak guest starts
- **THEN** the Keycloak guest is shut down and the owner is told

### Requirement: Inventory and configuration baseline
The guest SHALL join the Ansible group `keycloak` as host `keycloak_01`, receive the Baseline role, use its own per-Role SSH key `keycloak`, and have an SSH alias on the operator's machine.

#### Scenario: Baseline is stable
- **WHEN** the Baseline play is run a second time against `keycloak_01`
- **THEN** it reports `changed=0`

#### Scenario: Operator login
- **WHEN** the operator runs `ssh keycloak-01 'hostname'`
- **THEN** the guest's host name is printed using the `keycloak` key

### Requirement: Live VM protection
The guest SHALL be treated as a Live VM, so that a run without `--check` is refused unless `live_apply=true` is passed.

#### Scenario: Unapproved real run
- **WHEN** a play targets `keycloak_01` without check mode and without `live_apply=true`
- **THEN** the run stops at the Live VM guard

### Requirement: Production-mode Keycloak with its own database
The guest SHALL run Keycloak in production mode against a dedicated PostgreSQL container, in one Compose project under `/srv/services/keycloak`, and SHALL NOT use development mode or the embedded H2 database.

#### Scenario: Server mode
- **WHEN** the Keycloak container's start command and database vendor are read
- **THEN** the command is `start` with an external PostgreSQL database
- **AND** it does not contain `start-dev`

### Requirement: Pinned images
Every image in the project SHALL be referenced by an explicit version tag set in the role defaults, never `latest`.

#### Scenario: Image references
- **WHEN** the rendered Compose file is searched for image lines
- **THEN** each carries a version tag and none ends in `:latest`

### Requirement: Loopback-only container ports
Keycloak's web and management ports SHALL be published on the guest's loopback address only, the database SHALL publish no port, and Traefik SHALL be the only container listening on the guest's LAN and tailnet addresses (ports 80 and 443).

#### Scenario: Listening sockets
- **WHEN** the guest's listening TCP sockets are listed
- **THEN** the Keycloak ports are bound to the loopback address and only Traefik is bound to ports 80 and 443
- **AND** no PostgreSQL port is bound outside the Compose network

### Requirement: Secrets only from private variables
The administrator password and the database password SHALL come from the gitignored `group_vars/keycloak/private.yml` and SHALL NOT appear in the repository, the vault, command lines or logs.

#### Scenario: Repository scan
- **WHEN** the repository and the vault's hand-written notes are searched for the secret values
- **THEN** no match is found

#### Scenario: Export of generated notes
- **WHEN** the vault export script runs after deployment
- **THEN** the generated notes contain no Keycloak administrator login

### Requirement: Stable issuer host name
Keycloak SHALL be configured with one fixed public host name, `sso.homelab.mangolabs.co`, and every token issuer SHALL be `https://sso.homelab.mangolabs.co/realms/<realm>`. The name SHALL NOT be changed once a client uses it.

#### Scenario: Discovery document
- **WHEN** a client requests the OpenID discovery document of a realm
- **THEN** the reported `issuer` equals the realm URL on the fixed host name
- **AND** the document lists no `localhost` or address

### Requirement: Survives restarts
The containers SHALL restart automatically after a guest reboot or a crash and SHALL report health through Compose health checks.

#### Scenario: Reboot
- **WHEN** the guest is rebooted
- **THEN** both containers return to the healthy state without manual action

### Requirement: Memory limits
Each container SHALL carry a memory limit so that the guest's 2 GiB is not exhausted by one process.

#### Scenario: Limits applied
- **WHEN** the running containers are inspected
- **THEN** Keycloak and PostgreSQL each show a non-zero memory limit

### Requirement: Backups
The guest SHALL be included in the Proxmox Backup Server job, and a nightly database dump SHALL be written on the guest and kept for 7 days.

#### Scenario: Dump retention
- **WHEN** the dump job has run for more than 7 days
- **THEN** only the last 7 daily dumps remain

#### Scenario: Restore proof
- **WHEN** a recent dump is restored into a scratch PostgreSQL container
- **THEN** the restored database lists the `meridian`, `dataplatform` and `homelab` realms

### Requirement: Monitoring
The service catalog SHALL list Keycloak so the monitoring guest probes the discovery document at `https://sso.homelab.mangolabs.co` and alerts when it stops answering.

#### Scenario: Probe result
- **WHEN** Keycloak is running and the monitoring guest evaluates the catalog
- **THEN** the Keycloak probe reports up

### Requirement: Guest joins the tailnet
The guest SHALL join the owner's tailnet through the `tailscale` role with the standing tag `tag:homelab` and the Tailscale host name `keycloak`, without accepting tailnet DNS, and SHALL NOT publish anything with `tailscale serve` or Funnel.

#### Scenario: Peer is online
- **WHEN** the tailnet status is read from the operator's machine after the join
- **THEN** a peer named `keycloak` is listed as online with the tag `tag:homelab`

#### Scenario: Nothing published by Tailscale
- **WHEN** `tailscale serve status` and `tailscale funnel status` are read on the guest
- **THEN** both show nothing published

### Requirement: HTTPS through the standard reverse proxy
Keycloak SHALL be published only through the guest's Traefik project on ports 80 and 443, with Traefik forwarding to the loopback port of the Keycloak container and setting the forwarded scheme and client address headers, and HTTP SHALL redirect to HTTPS.

#### Scenario: HTTPS answer
- **WHEN** a client requests `https://sso.homelab.mangolabs.co/realms/master/.well-known/openid-configuration`
- **THEN** it receives HTTP 200 with a certificate that validates against the public roots

#### Scenario: HTTP redirect
- **WHEN** a client requests the same path over HTTP on port 80
- **THEN** it is redirected to HTTPS

### Requirement: Correct scheme and client address behind the proxy
Keycloak SHALL trust forwarded headers from the local proxy so that requests arriving through Traefik are treated as HTTPS, and sign-in SHALL work with the realm's `sslRequired` set to external.

#### Scenario: Browser sign-in from the LAN and the tailnet
- **WHEN** a LAN browser and a tailnet browser each open a realm's account page
- **THEN** both show the login form without an "HTTPS required" error

### Requirement: Reachable from the LAN and the tailnet only
Devices on the home LAN and devices on the tailnet SHALL reach Keycloak on ports 80 and 443; no router rule, public DNS record or Funnel SHALL publish it to the internet, and no other port of Keycloak or its database SHALL be reachable from the LAN.

#### Scenario: Other ports closed
- **WHEN** a LAN device connects to the guest on ports 8080, 8443, 9000 and 5432
- **THEN** each connection is refused or times out

#### Scenario: Not public
- **WHEN** `sso.homelab.mangolabs.co` is looked up through a public resolver
- **THEN** it returns no address (NXDOMAIN or no answer)

### Requirement: Tagged tailnet devices are granted
Every tagged tailnet device SHALL be allowed to reach the guest on port 443, as the owner decided.

#### Scenario: Tagged client
- **WHEN** a tagged tailnet host requests a realm's discovery document at the `sso` name
- **THEN** it receives HTTP 200

### Requirement: Firewall and SSH rules
The guest's firewall SHALL allow ports 22, 80 and 443 from the LAN range and the tailnet range only, with key-only SSH, and no other inbound allow rule.

#### Scenario: Firewall rules
- **WHEN** the guest's firewall rules are listed
- **THEN** ports 22, 80 and 443 are allowed from the LAN and tailnet ranges
- **AND** no other inbound allow rule exists

### Requirement: Operator reach away from home
The operator SHALL reach the guest by SSH from outside the home through its tailnet address, with an alias that tries the LAN first and the tailnet second.

#### Scenario: Away from home
- **WHEN** the operator runs `ssh keycloak-01` from a network that cannot see the LAN
- **THEN** the session opens over the tailnet

### Requirement: One fixed name
Keycloak SHALL be addressed only as `sso.homelab.mangolabs.co`, and the realm issuers SHALL be `https://sso.homelab.mangolabs.co/realms/<realm>` whether the client is on the LAN or on the tailnet.

#### Scenario: Same issuer from both networks
- **WHEN** a LAN client and a tailnet client each request a realm's discovery document
- **THEN** both reports carry the same `issuer` value on the `sso` name
- **AND** the document lists no `localhost`, LAN address or tailnet address

### Requirement: Caller-aware internal DNS record
The record SHALL be one entry in the AdGuard masterlist (`dns_custom_records`) carrying the guest's LAN address and its Tailscale address, deployed to both resolvers, so that a LAN caller receives the LAN address and a tailnet caller receives the Tailscale address.

#### Scenario: LAN query
- **WHEN** a LAN client asks either resolver for the `sso` name
- **THEN** the answer is the guest's LAN address

#### Scenario: Tailnet query
- **WHEN** a tailnet client asks either resolver for the `sso` name
- **THEN** the answer is the guest's Tailscale address

### Requirement: Record is served only once Keycloak answers
The entry SHALL start in the planned list (`dns_planned_records`, answered with NXDOMAIN) and SHALL be moved to the deployed list only after the discovery document answers through Traefik on the guest.

#### Scenario: Before promotion
- **WHEN** the entry is in the planned list
- **THEN** both resolvers answer NXDOMAIN for the `sso` name

#### Scenario: After promotion
- **WHEN** the entry is moved to the deployed list and the resolvers are reconciled
- **THEN** both resolvers answer with the addresses above

### Requirement: Record kept out of the repository
The real addresses of the entry SHALL live only in the gitignored `records.yml`, and the committed `records.example.yml` SHALL carry a placeholder entry.

#### Scenario: Repository scan
- **WHEN** the committed files are searched for the guest's addresses
- **THEN** no match is found

### Requirement: Wildcard certificate by DNS challenge
Traefik SHALL serve a Let's Encrypt certificate that covers `sso.homelab.mangolabs.co` through the existing wildcard for the home domain, obtained by the Cloudflare DNS challenge, and the first issuance on the guest SHALL use the staging endpoint before production.

#### Scenario: Certificate
- **WHEN** the served certificate is inspected after the production issuance
- **THEN** it is issued by Let's Encrypt and covers the `sso` name

### Requirement: Client hosts resolve the name
A host that signs users in against Keycloak SHALL resolve the `sso` name through the homelab resolvers, on the LAN by the router's DNS setting and on the tailnet by Split DNS for the home domain, including from its containers.

#### Scenario: Resolution from a client container
- **WHEN** a container on a client host looks up the `sso` name
- **THEN** it receives the address for the network the host is on

### Requirement: Three realms
The server SHALL hold three realms besides `master`: `meridian` for Meridian Finance, `dataplatform` for the Data Platform, and `homelab` for the homelab's own services and any later client onboarding. The `master` realm SHALL be used for administration of the server only.

#### Scenario: Realm list
- **WHEN** the administrator lists the realms
- **THEN** `master`, `meridian`, `dataplatform` and `homelab` are present

### Requirement: Realms are isolated
Users, clients, roles and sessions SHALL be separate per realm, so that a user of one realm cannot sign in to a client of another realm.

#### Scenario: Cross-realm sign-in
- **WHEN** a user created in any one of the three realms tries to sign in to a client of another of them
- **THEN** the sign-in is rejected

#### Scenario: Token issuer
- **WHEN** a token is issued in `dataplatform`
- **THEN** its `iss` claim ends in `/realms/dataplatform`

### Requirement: Realm definitions kept without secrets
Each of the three realms SHALL have a JSON definition in the repository that carries realm settings only and SHALL NOT carry users, passwords, client secrets or SMTP credentials.

#### Scenario: Definition scan
- **WHEN** the realm JSON files are searched for credential, secret and user entries
- **THEN** none are found

### Requirement: Import never overwrites a live realm
The deployment SHALL import a realm definition only when that realm does not yet exist, and a re-run SHALL leave existing realms and their users unchanged.

#### Scenario: Second deployment run
- **WHEN** the Compose project is deployed again after a user was added to `meridian`
- **THEN** the user still exists and the realm settings are not reset

### Requirement: Realm security baseline
Every realm other than `master` SHALL require HTTPS for external requests, enable brute-force protection, and keep self-registration off unless the realm's own decision record turns it on.

#### Scenario: Realm settings
- **WHEN** the settings of `meridian`, `dataplatform` and `homelab` are read
- **THEN** SSL is required for external requests
- **AND** brute-force protection is on
- **AND** registration is off

### Requirement: No mail-dependent flows in the staging release
The `meridian`, `dataplatform` and `homelab` realms SHALL start with email verification and mail-based password reset off, because no SMTP relay exists; turning them on for production is a separate change.

#### Scenario: Realm settings
- **WHEN** the realm settings are read
- **THEN** `verifyEmail` and `resetPasswordAllowed` are false

### Requirement: Administrator user in every realm
Each of the three realms SHALL have one administrator user, named `realm-admin`, that holds the `realm-admin` role of its own realm's management client, is required to configure a second factor at its first sign-in, and has no rights in any other realm or in `master`.

#### Scenario: Realm administrator signs in to its own realm
- **WHEN** `realm-admin` of a realm signs in to that realm's administration console
- **THEN** the console opens and shows only that realm
- **AND** a second factor is required at the first sign-in

#### Scenario: Realm administrator is confined
- **WHEN** `realm-admin` of one realm opens the administration console of another realm or of `master`
- **THEN** access is denied

### Requirement: Regular account in every realm
Each of the three realms SHALL have one regular user for the owner whose email address comes from the private variable `keycloak_owner_email`, with no administrative role, the email marked verified because no mail is sent, and a temporary password that must be changed at the first sign-in.

#### Scenario: Regular account sign-in
- **WHEN** the owner signs in to a realm's account page with the regular account
- **THEN** the sign-in succeeds after the forced password change
- **AND** the administration console of that realm is not available to the account

### Requirement: Users are created privately and once
The administrator and regular users SHALL be created by an idempotent step that runs only on the first deployment, takes every password and email address from the gitignored `group_vars/keycloak/private.yml`, never prints them, and never resets an existing user.

#### Scenario: Repository scan
- **WHEN** the repository, the vault and the deployment logs are searched for the owner's email address and the initial passwords
- **THEN** no match is found

#### Scenario: Second run
- **WHEN** the step is run again after a user has changed the password
- **THEN** the user and the changed password are unchanged

### Requirement: Meridian dashboard client
The `meridian` realm SHALL define `project-meridian-dashboard` as a public client with the standard flow and PKCE `S256`, whose redirect URIs, web origins and post-logout redirect URIs are `https://meridian.homelab.mangolabs.co` and `https://meridian.homelab.mangolabs.co/*`, with an access-token audience mapper adding `project-meridian-server`. The definition SHALL carry no secret.

#### Scenario: Client in the realm definition
- **WHEN** the `meridian` realm definition is read
- **THEN** `project-meridian-dashboard` is a public client with PKCE `S256` and redirect URI `https://meridian.homelab.mangolabs.co/*`
- **AND** it carries no secret

#### Scenario: Staging issuer accepts the dashboard
- **WHEN** a browser opens the authorization endpoint of `meridian` for this client with redirect URI `https://meridian.homelab.mangolabs.co/auth/callback`
- **THEN** the login page is shown and the callback host is accepted
- **AND** the access token's `aud` contains `project-meridian-server`

### Requirement: Meridian API audience client
The `meridian` realm SHALL define `project-meridian-server` as a bearer-only client that exists only as the audience the API checks, with no secret.

#### Scenario: Audience client in the realm definition
- **WHEN** the `meridian` realm definition is read
- **THEN** `project-meridian-server` is bearer-only with no secret

### Requirement: Meridian sign-in by email
The `meridian` realm SHALL use the email address as the user name, as recorded in Meridian's decision on email as username, so its administrator user carries the address from the private variable `keycloak_realm_admin_email` as well.

#### Scenario: Meridian user name
- **WHEN** a user is created in `meridian` with an email address
- **THEN** the user name equals that email address

### Requirement: Named administrator replaces the bootstrap account
After the first start the temporary bootstrap administrator SHALL be replaced by a named permanent administrator in `master` with a second sign-in factor, and the bootstrap account SHALL be deleted.

#### Scenario: Administrator accounts
- **WHEN** the `master` realm's users are listed after hardening
- **THEN** the bootstrap account is absent
- **AND** the named administrator has a second factor configured

### Requirement: Recovery without the web console
The owner SHALL have a documented recovery path that creates or resets an administrator from the guest's console, using the container's command-line tool, when the web console is unavailable or locked.

#### Scenario: Break-glass test
- **WHEN** the recovery steps are followed on the guest
- **THEN** a new administrator can sign in to `master`

### Requirement: Existing Keycloak instances stay untouched
Deploying this server SHALL NOT change DSH's Keycloak or Meridian's bundled Keycloak, and those applications SHALL keep their own issuers until a separate change moves them.

#### Scenario: Other instances after deployment
- **WHEN** the DSH and Meridian sign-in pages are tested after the deployment
- **THEN** both sign in as before
