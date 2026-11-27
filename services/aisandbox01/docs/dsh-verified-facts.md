# DSH facts verified against the pinned release

Pin: `@deepseek-ai/dsh@0.2.2-rc.1` (npm `latest` on 2026-11-12). Every claim below was checked in the
installed package inside `localhost/dsh:latest`, not in upstream master docs.

Re-check every line here when the pin changes; the change 3 gate must be rerun.

| # | Fact | Evidence |
|---|---|---|
| 1 | Pin resolves and reports itself | `dsh --version` → `0.2.2-rc.1` |
| 2 | Launcher flags `--profile`, `--patch <path>` (repeatable), `--dump-config`, `--dump-config-schema`, `--dump-default-config` | `dsh --help`; `lib/bin.js` |
| 3 | Web flags `--host`, `--port`, `--no-open`, `--public-url`, `--trusted-host <authority...>` (repeatable), `--tls-cert`, `--tls-key` | `dsh web --help`; `@deepseek-ai/dsh-web-app/lib/startup.js` `webCommand()` |
| 4 | `--host` takes **one concrete local IPv4/IPv6 literal**; wildcard addresses are rejected | `startup.js` option help; `isWildcardHost` import |
| 5 | Web UI is authenticated: the printed `dsh web:` URL carries a per-process launch token, exchanged for a signed session cookie; every API method and WebSocket stream checks it | `@deepseek-ai/dsh-web-app/README.md` §Listening, trust, and public deployments |
| 6 | Host/Origin fence accepts the listener's bind IP; any other browser-visible authority needs `--trusted-host` | same README section |
| 7 | Preset definition is `{id, name?, description?, order?, plugins[]}` | `@deepseek-ai/dsh-agent-preset-registry/lib/types/definition.d.ts` |
| 8 | Preset rows are `preset-<id>`; shipped ids are `standard`, `ptc`, `minimal`, `cordis`; registry row `agent-preset-registry` has `config.default` | `@deepseek-ai/dsh-web-app/presets/*.patch.yml`, `cordis.patch.yml` line ~590 |
| 9 | The web layer disables the base's per-agent tool rows so presets own agent tools: `tool-plugin-manager`, `tool-bash`, `tool-pwsh`, `tool-jobs`, `tool-fs`, `tool-fs-search`, `tool-skill`, `skill-filesystem`, `command-goal`, `tool-goal`, `plan-mode`, `compaction-basic`, `command-compact`, `tool-result-pruner`, `tool-subagent-control`, `tool-subagent`, `tool-subagent-fork`, `workflow-ptc`, `tool-workflow`, `agent-instructions`, `tool-todo`, `tool-web` | `@deepseek-ai/dsh-web-app/cordis.patch.yml` §the agent plane moves behind agent presets |
| 10 | `defineTool` and `ToolArgsError` are exported by `@deepseek-ai/dsh-tools` | `lib/types/schema.js` |
| 11 | `HarnessError` is exported by `@deepseek-ai/dsh-llm` (not `dsh-tools`) | `lib/types/schema.js` import line |
| 12 | Tool bodies receive `ToolRunContext`: `exec.agent?: Agent`, `exec.signal: AbortSignal`, immutable `callId`/`token` | `@deepseek-ai/dsh-tools/lib/types/contracts.d.ts` |
| 13 | The **runtime** Agent handed to a tool body exposes `id`, `session` (a Session with `id`), `ctx`, `dispatch` — `sessionId` is **undefined**. The tool must read `agent.session?.id` (falling back to `agent.sessionId`, then `agent.id`) | `@deepseek-ai/dsh-agent/lib/types/index.d.ts`; observed with a runtime probe (`exec.agent` key dump) |
| 14 | pi-ai route config is `{providers: {<route>: {api?, baseURL?, apiKeyEnv?, models?: [{id, name?, contextWindow?, maxTokens?}]}}}` | `@deepseek-ai/dsh-llm-pi-ai/lib/types/config.d.ts`, `catalog.d.ts` |
| 15 | The base mounts `llm-pi-ai` with no config (dormant, zero routes) | `@deepseek-ai/dsh-base/cordis.patch.yml` |
| 16 | DeepSeek key: `@deepseek-ai/dsh-llm-deepseek-api-key` resolves `apiKeyEnv` (default `DEEPSEEK_API_KEY`) through `@deepseek-ai/dsh-credentials-local` → `$DSH_HOME/.credentials.yaml` | base patch rows `llm-deepseek`, `credentials` |
| 17 | Out-of-tree plugins are installed into the profile with `dsh plugin --profile <name> <pnpm args>`, which forwards to **pnpm** in `$DSH_HOME/profiles/<name>`; pnpm must be on `PATH` | `dsh plugin --help`; `lib/plugin-*.js` |
| 18 | A plugin installed that way lands in `profiles/<name>/node_modules/<pkg>` and **resolves at boot**: a probe row naming it was applied | probe boot in `localhost/dsh:latest` |
| 19 | Invocation is `dsh <profile> [launcher flags] [app flags]`; `dsh web --patch /x --port N --no-open` applies the overlay and prints the launch URL. A launcher flag placed **after** an app flag is forwarded to the app (`--port 0 --no-open --patch …` → `error: unknown option '--patch'`) | probe boot, both forms |
| 20 | Startup prints `dsh web: http://<bind>:<port>/?token=<process token>` | probe boot |
| 21 | Plugin names resolve **from the profile directory**: a missing plugin fails with `Cannot find package '@dsh-local/probe' imported from <DSH_HOME>/profiles/web/`. A package placed in `profiles/web/node_modules/<name>` resolves, and its own `@deepseek-ai/*` imports resolve through sibling symlinks there to the pinned global install (verified with `defineTool` and `HarnessError` imports) | probe boots |
| 22 | `dsh plugin add file:…` works for dep-free packages, but a plugin that imports DSH packages would make pnpm fetch a second DSH tree from the registry at runtime; the deployment instead seeds the profile's `node_modules` from the image (pinned tree, offline) | probe runs |

## Why not `dsh plugin add`

`dsh plugin --profile web add file:/opt/dsh-plugin` installs the package, but pnpm then resolves the
plugin's own `@deepseek-ai/dsh-tools` / `dsh-llm` imports from the registry into a second DSH tree. The
deployment seeds `$DSH_HOME/profiles/web/node_modules` at image build instead:

- `@dsh-local/sandbox-dispatch` — the plugin package (image `COPY`);
- `@deepseek-ai/dsh-tools`, `@deepseek-ai/dsh-llm` — symlinks into the pinned global install.

The same directory is re-seeded by the entrypoint when missing, so an existing `dsh-home` volume also works.
Resolution root and symlink behaviour were verified by boot probes (facts 21–22).

23. **Internal networks break published ports.** A container attached only to an `internal: true` network gets
    no published-port proxy at all (no listener appears inside the Podman VM). Publishing needs a bridged
    network on the same container, listed **first**; `oauth2-proxy` and Keycloak therefore join `net-egress`
    as well as `net-proxy`.
24. **Keycloak tokens need an `aud` claim.** oauth2-proxy v7.7.1 fails the callback with
    `audience claims [aud] do not exist in claims` until the client carries an `oidc-audience-mapper`
    (`included.client.audience` = client id, access token only).
25. **`SameSite=Strict` breaks the OIDC callback.** The provider redirect is a cross-site top-level
    navigation, so the proxy's state cookie is not sent and the callback returns `403`. Use `lax`.
26. **PKCE is reciprocal.** A realm client with `pkce.code.challenge.method=S256` requires
    `--code-challenge-method=S256` on the proxy; otherwise Keycloak answers
    `Missing parameter: code_challenge_method`.
27. **Split-horizon endpoints are mandatory with `--skip-oidc-discovery`.** The browser-facing `issuer`,
    `login-url` and `redirect-url` use the public authority, while `redeem-url`, `oidc-jwks-url` and
    `profile-url` use the in-network Keycloak service; the public issuer must still resolve from the proxy
    for the `iss` check.
28. **Server-side exchange keeps the token out of logs.** When the gate performs `GET /?token=…` itself,
    gate and proxy logs contain zero occurrences of the token; `dsh web`'s own printed URL is the only place
    it appears. Browser history holds `/index.html` only.
29. **DSH session cookies survive restarts.** After `podman restart dsh-dsh-1` the browser reloaded straight
    into `/index.html` with no Keycloak login and no re-exchange; the signing grant persists in
    `.credentials.yaml` (`client-connection` / `browser-session`).
30. **Chromium will not store cookies from an untrusted origin.** A self-signed HTTPS harness never becomes
    authenticated in the browser, so the dev harness runs plain HTTP; TLS and `Secure` stay in the production
    profile (verified with `curl`, not with a browser).

31. **The gate must relay WebSocket upgrades.** The UI keeps a live connection to DSH; without an `upgrade`
    handler the client stays in "Reconnecting..." and workspace state never resolves: the composer shows
    "Loading workspaces..." forever, the dropdown offers only "Add workspace...", and clicking a workspace
    looks like a no-op. Relaying the 101 response and piping both sockets fixes all three symptoms.
32. **Node `fetch` ignores an explicit `Host` header.** The server-side exchange must use `http(s).request`
    with `headers: { host }`; with `fetch` DSH saw its internal address and minted a cookie bound to it, so the
    browser's cookie was rejected with "dsh web authentication required".
33. **A Compose service with `image:` but no `build:` never rebuilds.** The gate edits silently ran against the
    old image until a `build:` block was added and `up -d --build` was run; verify code inside the container,
    not only on disk.
34. **Cluster of UI symptoms, single cause.** "Reconnecting...", "Loading workspaces...", an empty workspace
    dropdown and dead workspace clicks appeared together in the dev harness; all were the missing upgrade
    relay, not workspace data.

35. **Containers cannot route into the host's Tailscale.** An internal-only network cannot reach
    `host.docker.internal` at all, and a request to a `100.64/10` address through Squid is refused (`403`
    by policy). Reaching a tailnet service needs a host-side TCP forwarder plus a bridged leg on the
    sandbox; a single-target forwarder bound on the host is enough and works on macOS and Linux.
36. **The macOS Application Firewall drops listeners from non-/usr/bin interpreters.** The forwarder
    answered from the host but refused connections from the Podman VM until it ran under
    `/usr/bin/python3`; LM Studio on the same path worked, which isolated the cause.
37. **The runner filters child env.** Only a whitelist (`PATH`, proxy vars, `INFERENCE_URL`, ...) reaches
    tasks, so `STRATA_BASE_URL`/`STRATA_API_KEY` had to be added or commands saw nothing in the sandbox.
38. **The strata model route works end to end.** DSH → host forwarder → tailnet answered a one-word prompt
    in 20 s (`ok`, 1.1K tok) using `deepseek-v4.1-flash-ista-das-coder`; the provider uses `apiKeyEnv`, so
    the key never appears in the rendered overlay.

## Corrections applied to design.md

- **D1 `--host`**: a wildcard bind is rejected, so the entrypoint resolves the container's own IPv4
  (`hostname -i`, first address) and passes it; `--trusted-host` must name every authority clients use.
- **D4 `HarnessError`**: imported from `@deepseek-ai/dsh-llm`; session id is `exec.agent?.sessionId`.
- **D2 plugin installation**: installed with `dsh plugin --profile web add file:/opt/dsh-plugin` (pnpm),
  so pnpm is part of the image; the patch row then names the package.
- **D3 preset rows**: row ids are `preset-standard`, `preset-ptc`, `preset-minimal`, `preset-cordis`; the
  overlay patches those rows and patches `agent-preset-registry` `config.default`.
- **D3 host rows**: the web layer already disables base per-agent tool rows (#9), so the overlay does not
  need to disable them; task 4.2 asserts no *enabled* row mounts them.
