# Spec Delta

## Purpose

Defines the dedicated agent guest as a first-class Homelab Role: one Terraform Stack, one set of declared inputs, and a clear line between what Terraform provides and what Ansible must add before the stack works.

## ADDED Requirements

### Requirement: The agent guest is declared in its own Stack
The agent-workbench Role SHALL be declared by exactly one Terraform Stack under `terraform/homelab/stacks/`, with its own local gitignored state, so the guest can be created or recreated without touching any other Role.

#### Scenario: One plan, one guest
- **WHEN** the Stack is planned
- **THEN** it reports exactly one new Standard VM and no changes to guests owned by other Stacks

#### Scenario: Rebuild from repository plus gitignored inputs
- **WHEN** the Stack is applied on a node with a Golden image template, using only committed files and that Stack's `terraform.tfvars`
- **THEN** the guest boots with its declared hostname, admin user and static address

### Requirement: The guest uses the cloud-init shape
The guest SHALL be cloned from the Golden image template on its hosting node using the cloud-init shape, because it is a new Ubuntu guest rather than an imported Live VM or an appliance.

#### Scenario: Template present before apply
- **WHEN** the Stack is about to be applied
- **THEN** a Golden image template exists on the chosen node and the plan clones from it

#### Scenario: No identity credentials committed
- **WHEN** committed Stack files are scanned for passwords, keys or tokens
- **THEN** only `.example` placeholders appear, and real values live in gitignored variables

### Requirement: Sizing is stated explicitly for model serving
The guest SHALL declare its cores, memory and boot disk size explicitly rather than inheriting an existing Profile, because local model inference needs more RAM and disk than any current Profile provides.

#### Scenario: Plan reports the declared size
- **WHEN** the Stack is planned
- **THEN** the guest shows the cores, memory and disk values from its variables, not a Profile default

#### Scenario: Undersized guest is rejected at verification
- **WHEN** the configured memory or disk is below the declared minimum for the selected model
- **THEN** configuration verification fails naming the variable to raise, rather than letting inference fail later

### Requirement: The Role joins the generated inventory and documentation
The Role SHALL appear in the Ansible inventory produced by the generator, with its own group, SSH user and key, and in the public Role table and Role-to-playbook map.

#### Scenario: Generator lists the Role
- **WHEN** the inventory generator runs after this Stack is applied
- **THEN** `hosts.yml` contains an agent-workbench group whose host carries the address from Terraform state

#### Scenario: Public docs describe the Role without real values
- **WHEN** the Role table and playbook map are read
- **THEN** they name the Stack, shape, sizing basis and Ansible layers, and contain no addresses, IDs or secrets

### Requirement: Terraform alone leaves the guest blank
After Terraform only, the guest SHALL be reachable with its admin user and SHALL NOT run a model server, Rakazo containers or a tunnel.

#### Scenario: Fresh guest has no services
- **WHEN** the Stack has been applied and Ansible has not run
- **THEN** SSH with the admin key succeeds and no model server port, Compose project or tunnel process exists

### Requirement: Removal is confined to this Role
Destroying or removing this Stack SHALL affect only the guest and the resources that Stack owns; other Roles, the NAS and the network path are untouched.

#### Scenario: Destroy removes one guest
- **WHEN** the agent-workbench Stack is destroyed
- **THEN** only its guest disappears from the node's inventory and every other Role still plans clean
