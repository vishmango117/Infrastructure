# Proposal

## Why

The DSH multi-sandbox stack was built and verified on a local Podman machine, but it runs nowhere in the Homelab: the only AI guest (`ai-sandbox`) is a hand-built imported VM with no reproducible configuration, and the stack's keys and credentials exist only on one laptop. Rebuilding that guest from code and deploying the stack onto it makes the environment recoverable, replaces every credential with a freshly generated one, and proves the same configuration on a real always-on host.

## What Changes

- Rebuild the `ai-sandbox` Role as a **cloud-init Standard VM** cloned from that node's Golden image, in a new Stack (`ai-sandbox-01`) that leaves the imported `vm-legacy` guest untouched until the replacement is verified and approved for retirement. New VM ID, MAC and address come from gitignored `terraform.tfvars`; the old guest is retired only after verification and explicit approval.
- Add an Ansible Installation role for the Role that installs **Podman** and the Compose provider (the local runtime the stack was verified on), creates the deployment user's filesystem layout, installs the service tree, generates every secret on the host, and brings the stack up as a Podman Compose project.
- Generate **new keys and credentials** as part of the rollout: the Role's SSH keypair on the controller, `administrator` authorized keys from the private vars, fresh SSH host keys, the stack's `client-token`/`runner-token-sb1…sb5`, the SSO client secret, the Keycloak bootstrap admin and realm user passwords, and the oauth2-proxy cookie secret. None of them is committed.
- Deploy the **full local configuration**: `compose.yaml` plus the `compose.sso-dev.yaml` overlay (Keycloak, oauth2-proxy, token-gate), with `SSO_HOST`/`SSO_BIND` set to the VM's LAN address and reachable only from the LAN for this change.
- Add verification that runs the stack's own acceptance suites on the VM and proves the browser SSO flow, so "deployed" means the same evidence the local host produced.

## Capabilities

### New Capabilities
- `homelab/ai-sandbox-vm`: the `ai-sandbox` Role as a rebuildable cloud-init guest — Stack shape, replacement policy for the imported VM, addressing from private vars, and retirement of the old guest.
- `homelab/ai-sandbox-dsh`: the DSH stack as a Role Installation — Podman runtime and Compose provider, filesystem layout, secret and key generation, stack deployment, health checks, upgrades and the verification evidence required.

### Modified Capabilities

None. No spec exists under this root yet, and no existing change's requirements are altered by this one.

## Impact

- `terraform/homelab/stacks/ai-sandbox/` switches module from `vm-legacy` to `vm-cloudinit`; the old guest's identity (VM ID, MAC, disk) is replaced, so it is a **BREAKING** replacement of that Role's current guest, not an in-place edit.
- New Ansible Installation role and playbook wiring, inventory membership (`ai_sandbox` group already known to `generate.py`), and `docs/` runbook entries.
- The service tree from `services/aisandbox01` is installed on the guest under `/opt/dsh`; the stack's `gen-secrets.sh` is the only secret generator.
- Podman on the guest diverges from the estate's Docker-based `compose_services` layer: this Role gets a purpose-built runtime role instead, and the divergence is documented.
- Real values (VM ID, MAC, address, keys, tokens) stay in gitignored files on the controller; committed files carry examples only.
- Out of scope: DNS integration for `<internal-domain>`, public exposure/TLS termination, data migration from the old guest, and any change to the other Roles. Running the apply workflow is likewise out of scope here.
