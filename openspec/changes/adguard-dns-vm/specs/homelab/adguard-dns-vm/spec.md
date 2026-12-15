# Spec Delta

## Purpose

Defines the DNS Role as a micro VM pair running AdGuard Home on both nodes: one gitignored masterlist of deployed and planned records, client-aware answers that map one shared name to LAN or Tailscale addresses by caller network, the resolvers on the tailnet with Split DNS, and a private vault copy of both record lists.

## ADDED Requirements

### Requirement: The Role is a micro cloud-init pair, one guest per node
The `dns` Stack SHALL create exactly two micro cloud-init VMs through `modules/vm-cloudinit`, one on `pve` and one on the second node, each cloned from the Golden image template on its own node. Sizing SHALL be the `small` Profile (1 core, 2048 MB memory, 16 GB boot disk). VM IDs, MAC addresses, static IPv4 addresses, gateway, DNS servers, template VM IDs and SSH keys SHALL come from the Stack's gitignored `terraform.tfvars`; committed files MUST contain placeholders only.

#### Scenario: Plan replaces exactly the old pair
- **WHEN** the Stack is planned with the real `terraform.tfvars`
- **THEN** the plan destroys exactly the two imported Pi-hole guests and creates exactly the two micro guests, and no other Stack's guest changes

#### Scenario: Both guests boot from the Golden image
- **WHEN** the plan is applied
- **THEN** each guest boots on its declared node, cloud-init creates the `administrator` account and the static address, and SSH with the Role key works on both

#### Scenario: Committed files carry no real identity
- **WHEN** the repository is scanned for VM IDs, MACs and addresses
- **THEN** only `.example` placeholders appear for this Role

### Requirement: The new pair keeps the old LAN addresses
The new guests SHALL take over the static LAN addresses and MAC addresses of the old Pi-hole pair. The router, the DHCP settings and the client configuration SHALL NOT change.

#### Scenario: Clients keep their resolvers
- **WHEN** the new pair answers after the cutover
- **THEN** a LAN client that queries the same resolver addresses as before receives DNS answers

### Requirement: AdGuard Home serves DNS and ad blocking on both guests
Both guests SHALL run AdGuard Home as one Compose service inside the existing `routing_dns` project, with the Traefik reverse proxy in front of the admin page. Each guest SHALL answer DNS on port 53 for the LAN, and the admin page SHALL require a login.

#### Scenario: Both resolvers answer
- **WHEN** a LAN client queries either guest on port 53
- **THEN** the client receives a DNS answer

#### Scenario: Ad blocking works
- **WHEN** a LAN client queries a domain on AdGuard Home's default block lists
- **THEN** the resolver blocks the domain

#### Scenario: The admin page is protected
- **WHEN** an unauthenticated request opens the admin page through the reverse proxy
- **THEN** the page asks for a login before it shows settings

### Requirement: One masterlist file is the source of truth for DNS records
Every custom DNS record SHALL live in the `dns` group's gitignored `records.yml`, under two lists: `dns_custom_records` for deployed records and `dns_planned_records` for planned or stopped ones. A committed `.example` SHALL document the shape. The Role SHALL add or remove deployed records on both guests through the AdGuard Home API, and a record change SHALL NOT restart the containers.

#### Scenario: Adding a record reaches both resolvers
- **WHEN** the operator adds an entry to the deployed list and runs the playbook
- **THEN** both guests answer the new names

#### Scenario: Removing a record retires it everywhere
- **WHEN** the operator removes an entry from the deployed list and runs the playbook
- **THEN** neither guest answers the removed names any more

#### Scenario: Re-running changes nothing
- **WHEN** the playbook runs again with an unchanged masterlist
- **THEN** the Role reports no changed tasks and no container restarts

### Requirement: Each deployed record answers per the caller's network
Each deployed entry SHALL carry a host name, a target description, a LAN address and an optional Tailscale address. The shared name `<host>.<domain>` SHALL answer the LAN address to clients on the LAN ranges and the Tailscale address to tailnet clients (`100.64.0.0/10`) when a Tailscale address is set.

#### Scenario: A LAN client receives the LAN address
- **WHEN** a client on the home LAN queries `<host>.<domain>` for an entry with both addresses
- **THEN** both resolvers answer the LAN address

#### Scenario: A tailnet client receives the Tailscale address
- **WHEN** a client on the tailnet queries `<host>.<domain>` for the same entry
- **THEN** both resolvers answer the Tailscale address

### Requirement: LAN-only entries and the `.ts.` name answer the same address everywhere
The name `<host>.ts.<domain>` SHALL answer the entry's Tailscale address to every client, and SHALL NOT exist without one. An entry with no Tailscale address SHALL answer its LAN address to every client on the shared name.

#### Scenario: A LAN-only entry answers everyone the same way
- **WHEN** any client queries `<host>.<domain>` for an entry with no Tailscale address
- **THEN** the answer is the LAN address, and no `.ts.` name exists for that host

#### Scenario: The Tailscale name answers from both networks
- **WHEN** any client queries `<host>.ts.<domain>` for an entry with a Tailscale address
- **THEN** both resolvers answer the Tailscale address

### Requirement: The masterlist wins over manual UI changes
The masterlist SHALL be the only authority for the names it manages. A rewrite or client-scoped rule added only in the admin page for a managed name SHALL be removed at the next playbook run. Manual rules the masterlist does not manage SHALL be left alone.

#### Scenario: Manual UI changes do not survive
- **WHEN** someone adds a rewrite in the admin page that is not in the masterlist, and the playbook runs
- **THEN** the rewrite is gone from both guests

#### Scenario: Unrelated manual rules survive
- **WHEN** the playbook runs after someone adds an ad-block rule the masterlist does not manage
- **THEN** that rule is still present on both guests

### Requirement: Planned records are listed but never served
Entries in `dns_planned_records` SHALL NOT create any DNS answer on either resolver. Promoting a record SHALL move its entry to the deployed list, and only then SHALL the Role apply it.

#### Scenario: A planned name does not resolve
- **WHEN** any client queries a name that only the planned list holds
- **THEN** neither resolver answers it

#### Scenario: Promotion makes a name live
- **WHEN** an entry moves from the planned list to the deployed list and the playbook runs
- **THEN** both resolvers answer it per the caller's network

### Requirement: The resolvers join the tailnet and serve both networks
Both DNS guests SHALL run Tailscale with MagicDNS acceptance off, and the tailnet's Split DNS for `<domain>` SHALL point at the resolvers' Tailscale addresses. The guests' own upstream resolution SHALL NOT depend on the tailnet.

#### Scenario: Names resolve with the LAN unreachable
- **WHEN** a client on the tailnet but off the home LAN queries `<host>.<domain>`
- **THEN** it receives an answer without reaching any LAN address

#### Scenario: The resolvers keep their own upstream path
- **WHEN** the guests' own resolver configuration is checked
- **THEN** it never points at the tailnet's MagicDNS, so no resolver loop exists

### Requirement: The Role can be deployed without the home LAN
Deploying and operating this Role SHALL NOT require a client on the home LAN. When the operator is off the home LAN, the controller SHALL be reachable through the on-demand Tailscale container on the operator machine — a temporary tailnet node that exposes a loopback SOCKS proxy and is authorized by a single-use auth key — and the playbook SHALL run from the controller that way.

#### Scenario: The controller answers through the on-demand container
- **WHEN** the operator is off the home LAN and starts the on-demand Tailscale container with a fresh single-use auth key
- **THEN** SSH to the controller's tailnet address through the container's loopback SOCKS proxy succeeds, and the playbook runs from the controller

#### Scenario: The temporary node is gone after the run
- **WHEN** the deployment session ends and the container is stopped
- **THEN** the ephemeral node no longer appears on the tailnet, and the auth key cannot be reused

### Requirement: Guests that publish tailnet-addressed services allow the tailnet range
A guest whose services the deployed records point at with Tailscale addresses SHALL allow `100.64.0.0/10` on those service ports in its host firewall.

#### Scenario: A tailnet client reaches the DSH SSO page and Keycloak
- **WHEN** a tailnet client opens the DSH SSO port and the Keycloak port by their shared names
- **THEN** both answer, and they refused before the rule existed

### Requirement: The Pi-hole pair retires after the cutover
The old Pi-hole guests SHALL be destroyed by the same Stack apply that creates the new pair, and their custom records and upstream resolvers SHALL be copied into the masterlist and the seed configuration before that apply. After the cutover, no Pi-hole container or Compose service SHALL remain in the repository.

#### Scenario: The old pair is gone
- **WHEN** the cutover apply has finished and the new pair answers
- **THEN** Proxmox no longer lists the old guests, and the Stack plans clean with only the two micro guests

### Requirement: The vault keeps a private copy of both record lists
The export script SHALL write the masterlist as a private generated note, `Deployed/DNS-Records.md`, with a Deployed table and a Planned table, inside the Obsidian vault, next to `VM-List` and `Current-Deployment`. The script SHALL refuse to write it inside the repository, and the rules text SHALL name it as one of the notes that hold live addresses.

#### Scenario: The export updates the copy
- **WHEN** the export script runs on the home network after a masterlist change
- **THEN** the vault note shows the same deployed and planned entries as the masterlist

#### Scenario: The repository stays clean
- **WHEN** the changed repository files are scanned for leaks
- **THEN** no live address or secret appears in a committed file
