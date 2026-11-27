# Spec Delta

## Purpose

Defines Tailscale on a Homelab guest: the guest joins the tailnet from a gitignored auth key, publishes one internal service over tailnet HTTPS, and stays reachable over SSH when the host firewall is on.

## ADDED Requirements

### Requirement: The guest joins the tailnet from a gitignored auth key
The role SHALL install Tailscale from the vendor package repository and join the tailnet with an auth key from a gitignored variable. A key that is empty or equals its placeholder MUST stop the role by name.

#### Scenario: Fresh guest joins
- **WHEN** the role runs on a guest that is not on the tailnet
- **THEN** the guest appears on the tailnet under its declared host name with a tailnet address

#### Scenario: Joined guest is left alone
- **WHEN** the role runs on a guest that is already on the tailnet
- **THEN** the role reports no changed task and does not use the auth key

#### Scenario: Missing key fails closed
- **WHEN** the auth key is empty and the guest is not on the tailnet
- **THEN** the role fails and names the variable

### Requirement: One internal service is published over tailnet HTTPS
The role SHALL publish the Rakazo web service on the tailnet with `tailscale serve`, with a certificate for the tailnet name. It MUST NOT use Tailscale Funnel or any public path.

#### Scenario: Tailnet device reaches Rakazo
- **WHEN** a device on the tailnet opens the HTTPS tailnet name of the guest
- **THEN** the Rakazo sign-in page loads with a valid certificate

#### Scenario: No public path exists
- **WHEN** the serve status is listed
- **THEN** it shows a tailnet-only listener and no Funnel entry

#### Scenario: Missing tailnet prerequisite is explained
- **WHEN** HTTPS certificates are not enabled in the tailnet
- **THEN** the role fails with a message that names the admin console setting

### Requirement: The host firewall does not cut off SSH on the tailnet
With the host firewall enabled, the guest SHALL stay reachable by SSH over its tailnet address from the owner's device.

#### Scenario: SSH over the tailnet works
- **WHEN** the owner connects to the tailnet address of the guest over SSH with the Role key
- **THEN** the login succeeds and password login stays off

#### Scenario: Reboot keeps access
- **WHEN** the guest reboots
- **THEN** it rejoins the tailnet and the published service answers again without a manual step
