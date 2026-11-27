# Spec Delta

## Purpose

Defines the DNS Role as a micro VM pair that runs AdGuard Home on both nodes, with one managed records file as the source of truth for custom DNS records, the Pi-hole pair retired, and a private vault copy of the records.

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

### Requirement: One records file is the source of truth for custom records
Every custom DNS record SHALL live in the `dns` group's gitignored private variables under one list, with a committed `.example` that documents the shape. The Role SHALL add or remove records on both guests through the AdGuard Home API, and a record change SHALL NOT restart the containers.

#### Scenario: Adding a record reaches both resolvers
- **WHEN** the operator adds an entry to the records file and runs the playbook
- **THEN** both guests answer the new names

#### Scenario: Removing a record retires it everywhere
- **WHEN** the operator removes an entry from the records file and runs the playbook
- **THEN** neither guest answers the removed names any more

#### Scenario: Re-running changes nothing
- **WHEN** the playbook runs again with an unchanged records file
- **THEN** the Role reports no changed tasks and no container restarts

### Requirement: Each record serves a LAN name and a Tailscale name
Each entry SHALL carry a host name, a LAN address and an optional Tailscale address. The Role SHALL apply `<host>.<domain>` for the LAN address, and `<host>.ts.<domain>` when a Tailscale address is set.

#### Scenario: A Tailscale address creates the second name
- **WHEN** an entry sets a Tailscale address and the playbook runs
- **THEN** both guests answer `<host>.ts.<domain>` with that address

#### Scenario: No Tailscale address, no second name
- **WHEN** an entry sets no Tailscale address
- **THEN** the resolvers never answer a `.ts.` name for that host

### Requirement: The records file wins over manual UI changes
The records file SHALL be the only authority for rewrites. A rewrite added only in the admin page SHALL be removed at the next playbook run.

#### Scenario: Manual UI changes do not survive
- **WHEN** someone adds a rewrite in the admin page that is not in the records file, and the playbook runs
- **THEN** the rewrite is gone from both guests

### Requirement: The Pi-hole pair retires after the cutover
The old Pi-hole guests SHALL be destroyed by the same Stack apply that creates the new pair, and their custom records and upstream resolvers SHALL be copied into the records file and the seed configuration before that apply. After the cutover, no Pi-hole container or Compose service SHALL remain in the repository.

#### Scenario: The old pair is gone
- **WHEN** the cutover apply has finished and the new pair answers
- **THEN** Proxmox no longer lists the old guests, and the Stack plans clean with only the two micro guests

### Requirement: The vault keeps a private copy of the records
The export script SHALL write the records file as a private generated note, `Deployed/DNS-Records.md`, inside the Obsidian vault, next to `VM-List` and `Current-Deployment`. The script SHALL refuse to write it inside the repository, and the rules text SHALL name it as one of the notes that hold live addresses.

#### Scenario: The export updates the copy
- **WHEN** the export script runs on the home network after a record change
- **THEN** the vault note shows the same records as the records file

#### Scenario: The repository stays clean
- **WHEN** the changed repository files are scanned for leaks
- **THEN** no live address or secret appears in a committed file
