# Tasks

## 1. Sandbox and wiring

- [x] 1.1 Add `sb5-strata`, `net-sb5` (`198.18.5.0/24`), `ws-strata`, secret `runner-token-sb5` and the Squid ACL to `compose.yaml` / `proxy/squid.conf`. Verified: `podman compose config -q`, SB5 healthy.
- [x] 1.2 Register SB5 in `manager/common.py`, `manager/registry.json`, the dispatch plugin, the preset template, `gen-secrets.sh` and both env examples. Verified: manager lists `SB5 Strata`; `SB5 Strata` appears in the DSH preset picker.

## 2. Tailnet access through the host

- [x] 2.1 Add `scripts/tailnet-forward.sh` (single-target TCP forwarder; prefers `/usr/bin/python3` for the macOS firewall) and document it in `README.md`. Verified: the forwarder answers from the host.
- [x] 2.2 Pass `STRATA_BASE_URL` / `STRATA_API_KEY` into SB5 and the DSH service, with `NO_PROXY` for the host name. Verified: a manager task in SB5 returns the strata model list; the DSH container fetches it directly.
- [x] 2.3 Add the `strata` provider to the DSH overlay (`apiKeyEnv: STRATA_API_KEY`, `STRATA_MODELS`). Verified: the model picker lists `deepseek-v4.1-flash-ista-das-coder` and a one-word prompt answered `ok` in 20s.

## 3. Behaviour checks

- [x] 3.1 Add `tests/foundation/test_strata.py`: SB5 reaches strata through the host and has no direct tailnet route. Verified on macOS: 2 passed.
- [x] 3.2 Run the affected suites. Verified: `tests/manager` 90 passed, `tests/foundation` 76 passed, `tests/dsh/test_composed_config.py` 18 passed, `tests/sso` 3 passed, plugin tests 13 passed (inside the DSH image).
- [x] 3.3 Document the isolation trade-off (bridged leg bypasses Squid) and the production forwarder. Verified in `README.md` "Sandboxes" and "Strata over the host's Tailscale".
