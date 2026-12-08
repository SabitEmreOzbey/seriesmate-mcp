# Connect the public MCP tools to Seriesmate's catalogue

Status: the user applied the SQL backend and supplied a successful postcheck at
2026-12-08T19:34:46Z. RPC fingerprint and backend-only grants match expectations;
the existing search RPC fingerprint is unchanged. Edge deployment, signing-secret
setup and the Worker source switch are still pending. No production operation
was performed by the agent.
The default Worker remains in seed mode until explicitly configured otherwise.

## First checkpoint

In the Seriesmate app checkout, apply exactly:

```text
supabase/migrations/20261208000000_mcp_catalog_readonly.sql
```

Then run `supabase/scripts/mcp_catalog_postcheck.sql` and inspect/share its result.
The migration creates one backend-only RPC and four private helpers. It does not
modify the app's existing functions or catalogue rows. It stops if the verified
search baseline changed or the RPC already exists. Do not blindly push other
pending migrations from the app checkout. SQL Editor application does not record
migration history automatically; reconcile the exact applied version before a
later normal CLI migration push.

## After the SQL result is verified

The verified SQL checkpoint is complete. Do not reapply the migration. From this
folder, run the prepared helper with the app checkout path:

```sh
./configure-catalogue.command /Users/sabitemreozbey/Developer/seriesmate_new/frontend/app
```

The helper reads the already linked project's public reference, generates a secret
locally, stores it on both platforms, deploys only the Edge Function and activates
the Worker. It reuses existing CLI credentials, does not run migrations and does
not transfer the Supabase administrative key. A temporary secret file is owner-only
and removed on exit. If a command fails, stop and inspect the error before retrying;
a retry rotates the secret and may briefly interrupt an already active bridge.
Mocked success/failure checks verified matching secrets, command order, deployment
flags, cleanup and that a failed secret upload prevents source activation.

Manual equivalent:

1. Generate a random 32-byte lowercase hexadecimal signing secret locally.
   Store the same value as `SERIESMATE_MCP_CATALOG_SECRET` in Supabase Edge secrets
   and Cloudflare Worker secrets. Never send it through chat or commit it.
2. Deploy only `mcp-catalog` from the app checkout, with
   `supabase functions deploy mcp-catalog --no-verify-jwt --project-ref YOUR_PROJECT_REF`.
   Although gateway JWT verification is off, the handler requires HMAC authentication;
   it is not an anonymous database gateway. The native Supabase service-role key
   remains inside Supabase and is never given to Cloudflare or the MCP client.
3. Configure these non-secret Worker variables in the deployment configuration:

   ```json
   "vars": {
     "SERIESMATE_SOURCE": "seriesmate",
     "SERIESMATE_CATALOG_URL": "https://YOUR_PROJECT_REF.supabase.co/functions/v1/mcp-catalog"
   }
   ```

   Add them to the existing `wrangler.jsonc`, leaving the name, compatibility and
   domain allowlist unchanged. Keeping the source variables in the config avoids
   accidentally overwriting dashboard-only variables during future deployments.
   The adapter accepts only a fixed HTTPS `*.supabase.co/functions/v1/mcp-catalog`
   URL; arbitrary URLs, paths, credentials and redirects are rejected.
4. Build and deploy the updated Worker from this folder. Existing narrowed Wrangler
   credentials can be reused; no billing, DNS or database-management scope is needed.
   Refresh the ChatGPT custom connection's metadata and start a new conversation.
5. Verify through your ChatGPT connection: title IDs must begin `seriesmate:` and
   `get_title` must return `source: seriesmate`. A failure must not turn into seed
   suggestions. The agent does not query production directly during development.

## Behaviour and safety

- Only `search_titles`, `get_title`, `get_similar_titles`. No personal data or writes.
- Query max 100 characters in real-catalogue mode, with the limit advertised in
  `tools/list`; other bounds remain unchanged. Bigint identities are strings.
- Text search checks at most 50 candidates; discovery/similarity at most 500 popular
  candidates. `total` is within this pool, not the entire live catalogue.
- Missing durations do not pass time filters. Series duration is the maximum valid
  stored `episode_run_time` value. A single last episode is not used as a substitute.
- No synchronous or background TMDB fetch, seeding or metadata refresh is triggered.
- Mood matching uses genre heuristics, not editorial mood data. Family is not an age
  rating. Unknown release year is represented as 0 and must not be displayed as a year.
- HMAC signs the body, timestamp and nonce without transmitting the shared secret.
  Replay protection is bounded by a 60-second clock window and per-isolate nonce cache.
- The Edge Function can call only one fixed read-only RPC. The Worker projects its
  response onto the public schema, limits its size and sanitizes errors. No automatic
  retries or seed fallback are performed after backend failure.
- Real-catalogue mode now requires the CATALOGUE_QUOTA SQLite Durable Object.
  One fixed identity enforces at most 30 admitted tool calls per rolling 60 seconds
  across all Worker isolates and hostnames. Missing/failed quota stops backend access.
  The local throttle remains an additional prefilter. See `cost-protection.md`.
- Supabase deployment/grants and production performance still need user verification.

Backend source and detailed rollout notes are in the Seriesmate app checkout at
`supabase/functions/mcp-catalog/` and `docs/mcp-catalog-bridge.md`. The signing,
input-validation and handler modules copied into `src/bridge/` must stay identical
across the two repositories; tests here exercise the same signed request boundary.
