# Proxmox Inventory

The real inventory (nodes, VM IDs, addresses, MACs) is the private Masterlist in `docs/private/`, which is never committed. This public page records only the shape of the estate, by Role.

## Cluster shape

The cluster has **two nodes**: `pve`, the large node that hosts most guests, and a smaller second node that hosts the controller, the data-platform, the firewall guests, one DNS resolver on each node, the k3s control plane and the test guest. A third node was retired; its guests were moved onto `pve`. Guests are placed by Role in the private Masterlist; a Stack's `node_name` must always match the node the guest actually runs on, or the plan wants to replace it. Quorum needs both nodes (see `operations-runbook.md`).

Every Role below is managed by Terraform except the NAS, which has its own change. "Stack" is the directory under `terraform/homelab/stacks/`. "Shape" is the module in `terraform/homelab/modules/` (see `homelab-vm-shapes.md`).

| Role | Kind | Stack | Shape | Managed by Terraform | Ansible |
|---|---|---|---|---|---|
| coreservices | Standard VM (Live) | `coreservices` | older | yes (imported) | yes |
| gameservices | Standard VM (Live) | `gameservices` | older | yes (imported) | yes |
| dns | Two micro VMs (new) | `dns` | cloud-init | yes (created) | yes (`adguard_dns`) |
| media | Standard VM | none yet | cloud-init | planned (new) | planned |
| ai-sandbox-02 (Hermes) | Standard VM | `ai-sandbox-02` | cloud-init | yes (created) | yes |
| ai-sandbox-03 (Rakazo) | Standard VM | `ai-sandbox-03` | cloud-init | yes (created) | Baseline and Docker |
| bastion (jumpbox) | Standard VM | `bastion` | cloud-init | yes (created, second node) | Baseline |
| remote-access | Standard VM (Live) | `remote-access` | older | yes (imported) | yes |
| finance | Standard VM | `finance` | cloud-init | yes (rebuilt from the Golden image) | Baseline and Docker |
| k3s-main | 3 Standard VMs (one control plane, two workers); all stopped, start at boot off | `k3s-main` | cloud-init | yes (created) | yes |
| keycloak | Standard VM (`keycloak-01`, Micro-plus: 2 cores, 2 GiB, 16 GB, second node) | `keycloak` | cloud-init | yes (new) | Baseline, Docker, `keycloak` and `traefik` projects, Tailscale (reach and SSH only); central identity server, see `keycloak.md` |
| monitoring | Standard VM (`monitoring-01`, 2 cores, 2 GiB, 32 GB, second node) | `monitoring` | cloud-init | yes (created) | Baseline, Docker, `observability` project |
| controller | Standard VM (Live) | `controller` | older | yes (imported) | Baseline only |
| data-platform | Standard VM (Live) | `data-platform` | older | yes (imported) | Baseline only |
| dev-sandbox | Standard VM (Live) | `dev-sandbox` | older | yes (imported) | Baseline only |
| ai-sandbox | Standard VM (Live) | `ai-sandbox` | older | yes (imported) | Baseline |
| ai-sandbox-01 | Standard VM (new) | `ai-sandbox-01` | cloud-init | yes (new) | yes (`dsh_stack`) — the imported `ai-sandbox` guest is retired only after verification |
| firewall | Appliance VM | `firewall` | appliance | yes (shell only) | no |
| windows-desktop | Desktop VM | `windows-desktop` | appliance | yes (shell only) | no |
| golden image templates | Templates | `templates` (`pve`), `templates-<node>` (second node) | none | yes (one template on each node) | no |
| cs-test | Standard VM (throwaway) | `cs-test` | cloud-init | yes (created, 32 GB disk) | yes (`cs_test` group; not a Live VM) |
| nas | Appliance VM | none | none | no (own change) | no |

## Categories

Powered-off guests stay off. Category is independent of power state: core guests are production infrastructure and are protected; auxiliary guests are expedient and may be off or reaped.

| Category | Roles |
|---|---|
| core | controller, coreservices, data-platform, dns, finance, gameservices, k3s-main, remote-access, nas |
| auxiliary | ai-sandbox (ai-sandbox-01, ai-sandbox-02), cs-test, dev-sandbox, firewall, windows-desktop, golden image templates |
