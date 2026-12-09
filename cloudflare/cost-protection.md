# Catalogue cost protection

Status: deployed by the maintainer; normal ChatGPT catalogue access verified after deployment.
Concurrency and restart tests were performed locally with mocked backend HTTP.

## Where the brake sits

Public MCP -> local throttle -> persistent global quota -> HMAC -> Edge -> fixed RPC.

In real-catalogue mode every tool call must obtain permission from one fixed
SQLite-backed Durable Object named `seriesmate-catalogue-global-v1`. Custom domain
and workers.dev do not select separate counters. SQL transactions serialize admission:
only 30 calls can be admitted in a rolling 60-second window, including failed backend
attempts. Each admission stores at most 30 timestamps. No IP, user ID, catalogue
record or credential is stored. State survives Worker instance restarts.

Quota exhaustion returns `rate_limited`; an absent, failed, malformed or timed-out
quota returns a sanitized `upstream_error`. Neither path calls Supabase. There is no
in-memory fallback. The existing per-isolate limiter remains a cheap prefilter.
MCP initialization and tools/list do not consume catalogue quota. Seed mode does
not call Supabase and retains its local throttle.

The Durable Object has no public HTTP route. Its fetch endpoint is accessible via
the Worker binding. The public handler still only exposes `/` and `/mcp`.

## Deploy

Run from this folder using existing narrowed Wrangler credentials:

```sh
npx --yes wrangler@4.172.0 deploy --no-bundle --config wrangler.jsonc
```

The reviewed config adds binding `CATALOGUE_QUOTA` and migration
`catalogue-quota-v1` creating SQLite class `CatalogueQuota`. This is Cloudflare
storage provisioning, not a Supabase database migration. Keep that binding and
migration on subsequent deployments. No new secret, login scope, Supabase change,
public route or plan upgrade is requested. Platform limits still depend on the
account plan. Do not remove the object or change its fixed name to reset quota.

Expected deployment output lists `env.CATALOGUE_QUOTA (CatalogueQuota)`.
Then verify a normal catalogue recommendation through the user's ChatGPT connection.
Do not load-test production. User-triggered live checks are separate from local tests.

## Verified locally

- 43 Node tests, including HMAC rejection, failed quota, async MCP gating and expiry.
- Real workerd: 40 concurrent calls through two Worker instances/two hosts admitted
  exactly 30 mocked backend requests. State remained exhausted after a runtime restart.
- Wrangler no-bundle dry run recognized the new SQLite Durable Object binding.

Run `npm test` and `node scripts/check-quota-runtime.mjs` with dependencies installed.
The runtime script uses a temporary SQLite directory, synthetic secret and mocked
outbound HTTP only; it removes its temporary state on exit.

## Remaining exposure

This is a backend admission limit, not an anti-DDoS service or hard billing ceiling.
Public Worker requests and Durable Object requests can still consume platform usage,
even when denied. An attacker can exhaust the shared quota and interrupt legitimate
users. Sustained allowed traffic can still reach 43,200 calls over 24 hours; there is
no daily quota yet.

Direct calls to the Supabase Edge URL still require a valid, recent HMAC signature.
Unsigned calls do not reach the database, but the Edge Function executes to reject
them. There is no new provider-level Edge ingress rate limit in this change. A leaked
signing secret would bypass the Worker quota via direct signed Edge calls; rotate
both copies if compromised. Supabase administrative credentials remain solely in
Supabase. WAF/provider ingress controls and account usage limits remain separate work.

Official references:
- https://developers.cloudflare.com/durable-objects/best-practices/access-durable-objects/
- https://developers.cloudflare.com/durable-objects/platform/pricing/
