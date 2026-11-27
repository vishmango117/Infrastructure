# Proposal

## Why

The strata inference box lives on the operator's Tailscale network (`<strata-tailnet-ip>:47832`). Sandboxes are
confined to internal networks and reach the outside only through Squid, which denies CGNAT/VPN destinations
by design, so no existing sandbox can use it. Running Tailscale inside the sandbox would add a second
identity, a TUN device and NET_ADMIN to a container that is otherwise capability-free.

## What Changes

- Add a fifth sandbox, `SB5` / `sb5-strata`, that reaches the strata endpoint through a **host-side TCP
  forwarder** (`scripts/tailnet-forward.sh`): the host's Tailscale membership provides reachability; the
  container gains nothing but a dial target.
- Give SB5 a bridged leg (`net-egress`) to reach the host forwarder, plus the usual internal `net-sb5` for
  the manager and Squid; the general egress policy stays in Squid with SB5 added as a source.
- Preset `STRATA_BASE_URL` / `STRATA_API_KEY` in the sandbox and add an `SB5 Strata` agent preset.
- Add a `strata` model route in DSH (`deepseek-v4.1-flash-ista-das-coder`) pointing at the same forwarder.
- Register SB5 in the manager registry, the dispatch plugin, secrets generation, env examples, docs and tests.

## Capabilities

### New Capabilities
- `strata-access`: how a sandbox reaches a tailnet service through the host, and the model route built on it.

### Modified Capabilities
- `sandbox-manager`: the registry is now SB1–SB5.
- `sandbox-egress`: SB5 is a first-class source with general public egress, and the proxy-only rule admits
  the documented direct leg to the host forwarder.

## Impact

Sandbox image reuses the `general` variant; no new image. New volume `ws-strata`, secret
`runner-token-sb5`, network `net-sb5`. The host must run the forwarder while SB5 is in use. SB5 is the least
isolated sandbox: its bridged leg bypasses Squid for programs that ignore proxy variables.
