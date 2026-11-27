---
tags: [guide, cloudflare, deployment, dns, tunnel, workers]
---
# Cloudflare

Cloudflare gives DNS, TLS certificates, tunnels, access control and a platform to deploy applications. This guide is the reference for future projects that deploy to Cloudflare.

## Where Cloudflare is used now
| Use | Where | Status |
|---|---|---|
| DNS challenge for TLS certificates | Traefik in the `routing_cloudflare` Compose project (gameservices Role) | Live |
| Cloudflare Tunnel and Cloudflare Access | Guests that must not open inbound ports | Planned in the OpenSpec change `rakazo-agent-vm` |
| Workers, D1, R2, KV | Future application projects | Plan, see "Deployment plans" |

The repository does not create the DNS zone, DNS records, tunnels or Access policies. The operator makes them in the Cloudflare dashboard or with `cf`.

## Agent setup on the operator machine
These steps follow `https://developers.cloudflare.com/agent-setup/prompt.md`. Do them again on a new machine.

1. Add the plugin marketplace: `claude plugin marketplace add cloudflare/skills`.
2. Install the plugin: `claude plugin install cloudflare@cloudflare`.
3. Run `/reload-plugins` in Claude Code, or start a new session.
4. Install the Cloudflare CLI: `npm install -g cf`. It needs Node.js 22.18 or later.
5. Do not run `cf auth login`. Use a scoped API token. See "Scoped access with API tokens".

The plugin gives these items:
- Skills, for example `cloudflare`, `cf-cli`, `wrangler`, `workers-best-practices`, `durable-objects` and `frameworks-on-cloudflare`. Skills need no access to the account.
- The MCP server `cloudflare` at `https://mcp.cloudflare.com/mcp`. It starts OAuth when an agent first uses a Cloudflare tool. Refuse that request. To stop the request, run `/mcp` in Claude Code and disable `cloudflare`.
- The plugin files are in `~/.claude/plugins/cache/cloudflare/`.

`~/.claude/CLAUDE.md` has this rule: use the `cf` CLI unless the project has a Wrangler configuration file.

For other agents (Codex, Pi, OpenCode), use the matching section of the setup page.

## Scoped access with API tokens
An OAuth login (`cf auth login`, `wrangler login`, MCP OAuth) gives an agent wide access to the account. Use one API token for each project. Give each token only the permissions and resources that the project needs.

### Procedure: create a scoped token
1. Log in to the Cloudflare dashboard.
2. Go to **Manage Account** > **Account API Tokens**. An account-owned token stays valid when a user leaves.
3. Click **Create Token**.
4. Start from a template in the table below, or click **Create Custom Token**.
5. Remove each permission that the project does not need.
6. Under **Account Resources**, select only the one account.
7. Under **Zone Resources**, select **Specific zone** and the one zone.
8. Under **TTL**, set an end date. Use 90 days or less.
9. Click **Continue to summary**, then click **Create Token**.
10. Copy the token value into the `.env.local` file of the project (see the next procedure). The dashboard shows the value one time only.

CAUTION: Do not use the Global API Key. `cf` does not support it, and it gives full access.

### Permission sets
| Job | Permissions | Resources |
|---|---|---|
| Deploy a Worker (no custom domain) | Account: Workers Scripts Edit; Account: Account Settings Read | One account |
| Worker on a custom domain or route | The set above, and Zone: Workers Routes Edit; Zone: Zone Read | One account, one zone |
| Worker with storage | Add only the store you use: Account: D1 Edit, Workers KV Storage Edit, or Workers R2 Storage Edit | One account |
| Traefik DNS challenge (`CLOUDFLARE_DNS_API_TOKEN`) | Zone: DNS Edit; Zone: Zone Read | One zone |
| Manage DNS records | Zone: DNS Edit; Zone: Zone Read | One zone |
| Cloudflare Tunnel | Account: Cloudflare Tunnel Edit | One account |
| Cloudflare Access policies | Account: Access: Apps and Policies Edit | One account |
| Read-only agent work through MCP | Read permissions only, and Account: Account Resources Read | One account |

If a command fails with an authorization error, add the one permission that the error names. Do not change the token to a wider template.

### Procedure: use the token with `cf`
1. Make sure that `.gitignore` in the project contains `.env*`.
2. Create `.env.local` in the project root.
3. Add the line `CLOUDFLARE_API_TOKEN=<token>`.
4. Add the line `CLOUDFLARE_ACCOUNT_ID=<account-id>`.
5. If the project uses one zone, add the line `CLOUDFLARE_ZONE_ID=<zone-id>`.
6. Run `cf auth whoami` in the project root. Expect the token, not a login.

`cf` uses `CLOUDFLARE_API_TOKEN` before any login profile. The token works only in the directory that holds the `.env.local` file.

### Procedure: use the token with the MCP server
1. Run `/mcp` in Claude Code and disable the OAuth server `cloudflare`.
2. Create `.mcp.json` in the project root with the content below.
3. Export the token in the shell before you start Claude Code: `export CLOUDFLARE_API_TOKEN=<token>`.
4. Start Claude Code in the project root and approve the project server.

```json
{
  "mcpServers": {
    "cloudflare-scoped": {
      "type": "http",
      "url": "https://mcp.cloudflare.com/mcp",
      "headers": { "Authorization": "Bearer ${CLOUDFLARE_API_TOKEN}" }
    }
  }
}
```

The MCP server cannot use a token that has **Client IP Address Filtering**. An account-owned token needs Account: Account Resources Read, so that the server can find the account.

### Procedure: remove access
1. Go to **Manage Account** > **Account API Tokens**.
2. Find the token of the project.
3. Click **Roll** to make a new value, or click **Delete** to stop all access.
4. Delete the old value from `.env.local` and from the CI secrets.

## Which CLI to use
| The project has | Use |
|---|---|
| `wrangler.jsonc`, `wrangler.json` or `wrangler.toml`, and no `cloudflare.config.ts` | Wrangler, from the project's own `node_modules` |
| Any other configuration, or no Cloudflare configuration | `cf` |
| A web framework (new project) | The framework's Workers guide, then `cf` |

Use one CLI for each project. Do not add a Wrangler file to a `cf` project. To find a `cf` command, run `cf cli search "<task>"`, then `cf schema <command>` or `--help`.

## Deployment plans
Choose the products from the need of the project. Use Workers for all new web projects. Do not start new projects on Pages.

| Need | Product |
|---|---|
| Static site, SPA or full-stack web application | Workers with Workers Static Assets |
| API or webhook handler | Workers |
| Next.js application | Workers with vinext (skill `nextjs-on-cloudflare`) |
| SQL records | D1 |
| Existing PostgreSQL or MySQL database | Hyperdrive |
| Configuration or read-heavy key-value data | KV |
| Uploads and large files | R2 |
| Shared state for each room, document or entity | Durable Objects |
| Background jobs | Queues or Workflows |
| Container image or Linux software | Containers |
| Publish a Homelab service to the internet | Cloudflare Tunnel with Cloudflare Access |
| TLS certificate for a LAN service | Traefik with the Cloudflare DNS challenge |
| Bot check on a form | Turnstile |

### Procedure: deploy a new Worker project
1. Create the project: `cf init`.
2. Run the project on the local machine: `cf dev`.
3. Send one real request to the local address and check the response.
4. Add the bindings (D1, R2, KV) that the project needs.
5. Put each secret into the Worker's secret store. Do not write secret values in commands, code or logs.
6. Preview the deploy: add `--dry-run` to the deploy command.
7. Deploy: `cf deploy`.
8. Open the deployed URL and check the response.

### Procedure: publish a Homelab service with a tunnel
CAUTION: Do not use quick (ephemeral) tunnel URLs. They are not an approved access path.

1. Create a named tunnel in the dashboard, one for each public endpoint.
2. Create the DNS record for the hostname in the zone.
3. Create a Cloudflare Access policy for the hostname.
4. Put the tunnel credential on the guest. Do not commit it.
5. Run `cloudflared` as a service on the guest.
6. Bind the application to loopback only. Do not open a firewall port.
7. Send a request without an Access credential. Expect the Access challenge.
8. Send a request with the Access credential. Expect the application.
9. Connect from another guest to the origin port. Expect a failure.

### Procedure: deploy from CI
1. Create an account-owned API token with the smallest scope that the job needs.
2. Store the token as a CI secret named `CLOUDFLARE_API_TOKEN`.
3. Store the account ID as a CI variable named `CLOUDFLARE_ACCOUNT_ID`.
4. Run the deploy command in the pipeline. Do not run `cf auth login` in CI.

## Where the secrets are
| What | File or place (never committed) |
|---|---|
| DNS challenge email and token for Traefik | `ansible/inventory/group_vars/all/private.yml`, `compose_services_env.routing_cloudflare` (`CLOUDFLARE_API_EMAIL`, `CLOUDFLARE_DNS_API_TOKEN`) |
| `cf` and MCP token for each project | `.env.local` in the project root (gitignored), or the shell variable `CLOUDFLARE_API_TOKEN` |
| CI deploy token | The CI secret `CLOUDFLARE_API_TOKEN` |
| Token list, end dates, roll and delete | Dashboard: **Manage Account** > **Account API Tokens** |
| Tunnel credential | The guest only |

## Gotchas
- If another tool named `cf` is on the `PATH`, use the command `cloudflare`. The package installs both names.
- `cf` is in beta. Its commands and configuration can change. Check `--help` before you use a command.
- `wrangler login` and `cf auth login` give wide access. Use a scoped API token for each project.
- Wrangler can overwrite variables and routes that you set in the dashboard. Make the configuration file agree with the dashboard before a deploy.
- A Worker that runs locally can still write to real (remote) resources. Check the bindings before a test that writes data.
- Cloudflare error pages (codes 52x or 1xxx) can come from Cloudflare or from the origin. The `cloudflare` skill helps find which one.

See [[Guide-Home-Services]] and [[Guide-Security-and-Scanning]].
