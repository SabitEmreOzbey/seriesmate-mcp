# Seriesmate MCP for Cloudflare Workers

This is the real, catalogue-only public MCP demo. It bundles 40 illustrative titles
and exposes `search_titles`, `get_title` and `get_similar_titles`. It has no
production database, user collections, feedback writes, external API keys, D1,
Durable Object or other service binding. The Python server remains available in
the parent repository for local/private use.

## Optional real Seriesmate catalogue

The prepared 0.2.0 Worker can use the read-only signed Supabase bridge. Follow
[catalogue-setup.md](catalogue-setup.md) after the backend SQL checkpoint is verified.
No production connection is enabled by default. `SERIESMATE_SOURCE=seriesmate`
requires both an approved Edge URL and a signing secret, and never falls back to
seed on failure. The administrative Supabase key stays only inside Supabase.

## Publish the prepared file

The release archive already includes `dist/seriesmate-mcp.js`: a self-contained
ES module with its SDK dependencies and seed data bundled. You do not need a
Hello World deployment, a local tunnel, a GitHub integration or a build service.

The dashboard's **Upload your static files** option serves static assets. It
does not install this dynamic MCP server. Use Cloudflare's official Wrangler CLI
to upload the prepared module directly:

```sh
cd /Users/sabitemreozbey/Developer/seriesmate-mcp/cloudflare
./deploy.command
```

For a source checkout without a compiled bundle, first run `npm ci && npm run build`.
For an extracted archive, run the command from its `cloudflare` folder instead.
Node.js/npm must be installed; use a supported current Node.js LTS release.
The script pins Wrangler to 4.172.0 and requests only `account:read`, `user:read`
and `workers_scripts:write` during browser-based Cloudflare login. Wrangler adds
`offline_access` for token refresh. OAuth credentials are stored in the OS
keychain via `--use-keyring`; Wrangler persists that keychain preference for later
invocations. After login, the script runs `wrangler deploy --no-bundle`. Review the Cloudflare authorization request in
your browser. No token needs to be copied into chat or source files.

Select the intended account if Cloudflare asks. The script creates or updates
only the Worker named **seriesmate-mcp** and enables its `workers.dev` address.
It does not add a paid plan, custom domain or DNS record. If a Worker with that
name already exists and contains another application, rename this deployment
before running the script. `wrangler.jsonc` is included with the prepared bundle
and sets the required `nodejs_compat` flag.

A successful deployment prints an address such as:

```text
https://seriesmate-mcp.YOUR-ACCOUNT.workers.dev
```

This is a template, not a deployed address. Open the actual root URL to inspect
the JSON status. The MCP endpoint is that URL with `/mcp` appended. An MCP endpoint
is a protocol service, so opening `/mcp` as a normal web page is not the client test.
After publishing, verify the tools from a real MCP client before connecting ChatGPT.

No Cloudflare account login or remote publication was performed while preparing
this package. Cloudflare Free-plan request and CPU limits still apply. Local
workerd tests do not establish production CPU use or guarantee free-tier fit.

## Deployment permission review

The original first release of `deploy.command` used bare `wrangler login`, which
requests every Wrangler default scope. That was unnecessarily broad and has been
corrected. Cancel a still-open old authorization request and rerun the current
script. Do not accept its original 31-permission request as necessary for this demo.

The new request excludes billing, DNS/zone, routes, KV, R2, D1 and other unrelated
product scopes. `workers_scripts:write` still covers Worker scripts/subdomains and
related management operations across the authorized account; it is not limited to
`seriesmate-mcp`. Use a separate account or a resource-scoped API token if you need
a boundary around one existing Worker. Creation of a new Worker may require broader
Workers product access; do not silently expand permissions after a denial.

“Background Access” refers to OAuth refresh access, not macOS screen control,
filesystem access, SSH, a remote desktop session, a permanent local daemon or a
public tunnel into this laptop. A stolen credential can still be used within its
Cloudflare permissions until it expires or is revoked, so credential storage and
scope selection matter. No code audit can guarantee zero risk.

Only approve the request on Cloudflare's actual authorization domain, normally
`dash.cloudflare.com`; the screenshot alone cannot verify the browser URL. Never
paste tokens into chat. If you already granted broad access, review/revoke the
Wrangler connection through Cloudflare's Connected Applications screen before
reauthorizing. Revoking the connection can affect other workflows using that login.
The narrow login has been checked against the installed Wrangler CLI's accepted
scope names; a real account deployment has not yet been verified.

## Optional custom domain

Once the workers.dev endpoint works, attach **mcp.seriesmate.com** to
this Worker through Cloudflare's Custom Domains workflow if your zone/account
supports it. The host is already allowlisted in the code. Domain/DNS/HTTPS
configuration is not automatically changed by this package. Do not replace the
root `seriesmate.com` site. Do not merely point an arbitrary DNS record at an IP.
The intended endpoint after verified domain attachment is:

```text
https://mcp.seriesmate.com/mcp
```

For a different Worker name or hostname, update the explicit host/origin allowlist
in `src/worker.mjs`, rebuild and redeploy; do not disable validation.

## ChatGPT connection after publishing

Add a custom MCP server/plugin named **Seriesmate MCP** with your verified HTTPS
`/mcp` URL. Select **No authentication** only for this synthetic, read-only demo.
The connection is public: anyone who knows the URL can query the demo catalogue.
It has no personal features. Install/select the connection in a new conversation,
then ask for three series whose episodes fit your time budget. Each recommendation
should be verified via `get_title`.

The script does not configure or install a ChatGPT plugin automatically. Account
and workspace restrictions may affect custom MCP connections. Never point a
no-auth public deployment at private data.

## Development

```sh
npm ci
npm test
npm run build
npm run check:deploy  # bundles/validates only; no publication
npm run dev          # local workerd, not a public tunnel
```

Maintainers can regenerate `src/catalogue.json` from the parent repository's seed
with `npm run generate:seed`. The companion `src/tool-contracts.json` contains the
three Python tool contracts. Keep these schemas and the catalogue aligned with
the Python implementation when changing either. The standalone release archive
needs neither Python nor the parent repository for deployment.

The entrypoint exports only the default Worker handler. Internal named exports
are for tests and must not be exposed as Cloudflare service entrypoints.

## Scope and limits

- Metadata is illustrative seed data. The model must not claim current factual
  runtimes, episode counts, streaming availability or age certification.
- Input limits, strict extra-field rejection, 400-character summaries and
  deterministic filters/ranking match the anonymous seed use case.
- MCP errors expose a safe structured envelope; personal tools do not exist.
- Real-catalogue mode enforces a persistent, shared 30-tool-call rolling minute
  quota through a SQLite Durable Object. Both public hosts share one fixed object.
  Missing or failed quota blocks backend access. Seed mode keeps its local throttle.
  This is not a total spending cap; see [cost protection](cost-protection.md).
- Request bodies are limited to 64 KiB. Host and browser-origin allowlists remain
  enabled. Origin-less MCP clients are accepted; CORS is not authentication.
- No dynamic updates, telemetry integration or upstream catalogue requests are
  included. No production data is bundled.
- Automated tests prove protocol behavior, not actual ChatGPT tool selection,
  public TLS, external OAuth consent or performance under the Free plan.

## Verified during preparation (2026-12-08)

- 27 Node tests passed, including MCP initialization, advertised tool contracts,
  actual tool calls, verification, invalid arguments and rejection of hidden writes.
- The bundle ran on Cloudflare's local workerd runtime through Wrangler.
- The official Python MCP client initialized a real HTTP session, inspected the
  three tools, retrieved and independently verified three constrained suggestions,
  and checked structured invalid-input/unknown-tool responses.
- Wrangler deployment dry run succeeded with no service bindings.
- The public Cloudflare deployment and actual ChatGPT connection remain untested.

References:
[Cloudflare remote MCP](https://developers.cloudflare.com/agents/model-context-protocol/guides/remote-mcp-server/),
[Workers static assets](https://developers.cloudflare.com/workers/static-assets/),
[Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/).
