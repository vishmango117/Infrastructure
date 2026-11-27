# Tasks

## 1. Pin and verify DSH facts

- [x] 1.1 Choose and pin an exact `@deepseek-ai/dsh` version and `node` LTS image digest. Build `images/dsh/Containerfile` with them. Verify `dsh --version` inside the image matches the pin.
- [x] 1.2 Inside the image, confirm each upstream fact listed in design Context and D4 against the pinned release's docs and types:
  - the `--patch` flag;
  - the `--trusted-host` flag;
  - preset row ids and the preset row format;
  - `defineTool` and `HarnessError` import paths;
  - the property name for the Agent session id;
  - `llm-pi-ai` route fields;
  - the out-of-tree plugin resolution mechanism;
  - how the Web UI authenticates browser clients (required because it is published on LAN and VPN).
  Record the findings in `docs/dsh-verified-facts.md`, with file references inside the installed package. Verify every design assumption is marked either confirmed or corrected. If one is corrected, update `design.md` before continuing.
- [x] 1.3 Save `dsh --profile web --dump-config` output from the stock pinned release to `docs/dsh-stock-config.txt`. Verify it lists the shipped preset rows and every host tool row, used as the baseline for D3.

## 2. Dispatch plugin

- [x] 2.1 Implement `dsh-plugin/` per design D4 (package.json, `index.js` with config validation and the four tools, manager client with polling/backoff, cancellation and error mapping). Verify `node --test dsh-plugin/test` passes inside the DSH image against the stub manager. Coverage: schema shape (no execution-sandbox parameter), invalid `sandboxId` rejection, command/argv exclusivity, each manager error code → `SANDBOX_*` error naming the sandbox, abort → cancel call, `X-DSH-Session` header.

## 3. Profile overlay, presets and model routes

- [x] 3.1 Write `dsh-profile/sandbox.patch.yml.tmpl` (design D3/D5) and `dsh-profile/render.mjs`. Verify that rendering with sample env values produces valid YAML containing the substituted inference host and models.
- [x] 3.2 Add the `dsh` service to `compose.yaml` per design D1 (entrypoint render → `dsh web ... --patch`, secrets, networks, volume, `${DSH_BIND}:${DSH_PORT}` port, `DSH_TRUSTED_HOSTS`), and add `DSH_BIND`/`DSH_PORT`/`DSH_TRUSTED_HOSTS`/`LMSTUDIO_MODELS` to both env examples. Verify the Web UI loads at `http://localhost:${DSH_PORT}` on macOS Podman, and loads from a second device when `DSH_BIND=0.0.0.0` and its address is in `DSH_TRUSTED_HOSTS`.
- [x] 3.3 Verify `read_only: true` works for the `dsh` service on the pinned release. If it does not, document the exception and the writable paths in `README.md`.

## 4. Automated stack tests (macOS Podman)

- [x] 4.1 Write `tests/dsh/test_dsh_container.py`: no runtime socket; runner addresses unreachable from DSH; manager reachable; credential file mode is 0600 and owned by the DSH user once a key is stored. Verify it passes on macOS Podman.
- [x] 4.2 Write `tests/dsh/test_composed_config.py`, which runs `--dump-config` with the overlay and asserts:
  - the default preset is `select-sandbox`;
  - `sb1`–`sb4` each mount exactly one dispatch row with the matching `sandboxId`;
  - the shipped presets have no plugins;
  - no reachable row mounts shell, terminal, fs, plugin-management or `subagent_*` tools;
  - the `lmstudio` route has the host's `baseURL`.
  Verify it passes on macOS Podman.
- [x] 4.3 Write `tests/dsh/test_credentials_absent.py`: read the stored DeepSeek key from the DSH container (skip if none), then assert it is absent from every sandbox's environment, `/workspace`, home and `/tmp`, and from the repo, `compose.yaml`, env files and built images. Verify it passes on macOS Podman with a key stored.

## 5. Model routing (macOS Podman)

- [x] 5.1 Start LM Studio on the Mac with a small model and set `LMSTUDIO_MODELS` to its id. Verify a DSH session using that model returns a response, and that with LM Studio stopped the session shows a provider error and no fallback model is used.
- [x] 5.2 Store a DeepSeek API key through DSH credential settings. Verify a DeepSeek model responds, and that after `$COMPOSE up -d --force-recreate dsh` it still responds without re-entering the key.
- [x] 5.3 With LM Studio running, submit a manager task to SB1 running `curl -s "http://$INFERENCE_HOST:1234/v1/models"` through the proxy. Verify it returns the model list, and that the same task in SB2 is refused by the proxy. Add this as `tests/dsh/test_sandbox_inference.py`, marked `requires_lmstudio`.

## 6. Operator end-to-end and audit verification (macOS Podman)

- [x] 6.1 Write `tests/dsh/E2E.md` with the exact prompts and steps:
  - SB1–SB4 `hostname && id -u && pwd`;
  - the `select-sandbox` refusal;
  - an SB2 instruction to run in SB3;
  - a stopped-SB1 failure;
  - cancelling `sleep 300` in SB3;
  - an SB2 → SB1 transfer request.
  Verify a second person (or a fresh session) can follow it without extra context.
- [x] 6.2 Write `tests/dsh/test_e2e_audit.py`, which asserts audit records for one task per SB from distinct session ids, no SB3 task from the SB2 session, `sandbox_unavailable` for SB1, a `cancelled` SB3 task, a `pending` transfer, and no task records for the `select-sandbox` session. Run E2E.md, then verify the test passes.

## 7. Documentation

- [x] 7.1 Extend `README.md` with:
  - DSH access (LAN/VPN URL, `DSH_BIND`/`DSH_TRUSTED_HOSTS`, plain-HTTP caveat until Traefik);
  - preset selection;
  - the pinned DSH version and the re-verification rule for upgrades;
  - LM Studio and DeepSeek setup;
  - where credentials live;
  - how the overlay overrides UI preset edits.
  Verify each documented command runs as written on macOS Podman.

## 8. Phase gate

- [x] 8.1 From `down -v`, run `pytest tests/foundation tests/manager tests/dsh` plus E2E.md and `test_e2e_audit.py` on macOS Podman. Record the pass summary and the DSH version in README "Verified hosts". Verify zero failures.
