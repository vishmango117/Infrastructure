# Spec Delta

## Purpose

Defines how the jumpbox is locked down: it accepts connections only over Tailscale, it connects out only to an approved list of LAN devices, and it forwards SSH only to that list.

## ADDED Requirements

### Requirement: Inbound traffic is accepted only over Tailscale
The jumpbox SHALL accept inbound SSH only on the Tailscale interface from tailnet addresses. It SHALL accept no inbound traffic from the LAN, and SHALL refuse every other inbound port.

#### Scenario: Tailnet SSH works
- **WHEN** a tailnet device connects to the jumpbox's tailnet address on port 22 with the Role key
- **THEN** the login succeeds

#### Scenario: LAN SSH is refused
- **WHEN** a LAN host connects to the jumpbox's LAN address on port 22
- **THEN** the connection does not complete

#### Scenario: Other ports are closed
- **WHEN** the jumpbox is scanned from the LAN and from the tailnet
- **THEN** only port 22 answers, and only on the tailnet

### Requirement: Outbound traffic is limited to the approved device list
The jumpbox SHALL deny outbound traffic by default. It SHALL allow outbound traffic only to the devices and ports in the approved list, which is declared in gitignored variables as device names with ports. Addresses SHALL come from the generated inventory or a gitignored override.

#### Scenario: Approved device is reachable
- **WHEN** the jumpbox connects to an approved device on an approved port
- **THEN** the connection succeeds

#### Scenario: Unlisted LAN device is refused
- **WHEN** the jumpbox connects to a LAN address that is not in the list, or to a listed address on an unlisted port
- **THEN** the connection does not complete

#### Scenario: Private ranges stay closed
- **WHEN** the jumpbox connects to any address in a private range that is not in the list, on any port including 443
- **THEN** the connection does not complete

#### Scenario: List holds no real address
- **WHEN** the repository is scanned for addresses
- **THEN** the committed list holds device names and ports only

### Requirement: A small set of public ports stays open for the jumpbox to work
The jumpbox SHALL allow outbound to public addresses only on TCP 443, UDP 41641 and 3478 (Tailscale), and UDP 123 (time). It SHALL resolve names only through resolvers that are in the approved list. Package sources SHALL use HTTPS.

#### Scenario: Tailnet stays up
- **WHEN** the firewall is on and the guest reboots
- **THEN** the guest rejoins the tailnet without a manual step

#### Scenario: Updates work over HTTPS
- **WHEN** the package cache is refreshed with the firewall on
- **THEN** the refresh succeeds with no plain-HTTP request

#### Scenario: Resolver outside the list stops lockdown
- **WHEN** a DNS server set for the guest is not in the approved list
- **THEN** the role refuses to enable the lockdown and names the resolver

### Requirement: SSH forwarding reaches only approved destinations
The jumpbox SHALL allow TCP forwarding only to the approved destinations and ports, and SHALL NOT allow agent forwarding. The jumpbox SHALL hold no private SSH keys.

#### Scenario: Jump to an approved device
- **WHEN** a client connects to an approved device with `ssh -J` through the jumpbox using the client's own key
- **THEN** the login to the device succeeds

#### Scenario: Jump to an unlisted device
- **WHEN** a client asks the jumpbox to forward to an unlisted address or port
- **THEN** the jumpbox refuses the forwarding

#### Scenario: No keys on the jumpbox
- **WHEN** the home directory of `administrator` is searched for private keys
- **THEN** none exists

### Requirement: Lockdown is staged and cannot cut off the operator
The role SHALL apply the lockdown only after it has confirmed that the operator can reach the guest over Tailscale. Until then it SHALL keep a temporary LAN SSH rule for the controller address only.

#### Scenario: Lockdown waits for the tailnet
- **WHEN** the guest is not yet on the tailnet
- **THEN** the role keeps the temporary controller rule and reports that lockdown is pending

#### Scenario: Lockdown removes the bootstrap rule
- **WHEN** the guest is on the tailnet and the lockdown variable is on
- **THEN** the temporary LAN rule is removed and LAN SSH is refused

#### Scenario: Rerun changes nothing
- **WHEN** the role runs again with no variable change
- **THEN** it reports no changed task
