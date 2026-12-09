# Verification record

## Current public-release checkpoint: 2026-12-09

- The user deployed the real-catalogue Worker, signed Edge Function and backend RPC.
- The user then deployed `CATALOGUE_QUOTA` and verified normal ChatGPT catalogue
  access: one search and three individual details succeeded with `source: seriesmate`.
- ChatGPT acceptance is complete for this public read-only path. Other real client
  sessions and real Seriesmate OAuth/account integration are not claimed.
- 66 Python tests and lint/format/tool-reference checks were repeated successfully
  on 2026-12-09. The latest Worker run passed 43 tests; local workerd verified quota
  concurrency and persistence. No production load test was performed.
- GitHub publication, remote CI and release tagging await the user's push approval.

The dated entries below are historical checkpoints. Earlier pending-deployment
statements describe their date, not the current hosted status.

## Initial implementation record

Date: 2026-12-07

Final checkout: `~/Developer/seriesmate-mcp`, branch `develop`. The clean locked
installation, lint/format, generated-reference check and all 66 tests were also
repeated successfully from this final checkout.

## Observed locally

- Clean `uv sync --locked --extra dev` succeeded from `uv.lock`.
- `uv run --locked pytest -q`: **66 passed**, no warnings, on macOS / Python 3.14.9.
- `ruff check .`: passed; `ruff format --check .`: passed.
- Generated tool-reference freshness check passed.
- Shared skill passed the skill-creator frontmatter/structure validator.
- Source distribution and wheel built successfully.
- An isolated wheel-resource check initialized all 40 seed titles without using
  the source repository's fixture path.
- Real official-SDK stdio subprocess session: initialize, list tools, bounded
  search, per-title verification, invalid-input envelope and idempotent feedback.
- Real loopback Streamable HTTP sessions: valid/invalid bearer authentication,
  user-specific collection, read-only feedback denial, anonymous demo tool list,
  hidden personal-tool denial and rate limiting.
- OAuth protected-resource metadata and 401 challenge passed over HTTP.
- Signed RS256 JWT HTTP session resolved the configured user and enforced scope.
  Unit tests rejected wrong signature/issuer/audience, expired/not-yet-valid tokens,
  missing required claims and malformed scopes. These tests use local keys,
  not a live external provider.
- Actual SQLite long-query cancellation and concurrent seed initialization passed.
- Offline snapshot converter dropped unapproved fields and pseudonymized synthetic
  user identifiers; preference persistence and cross-user exclusion tests passed.
- TMDB success, error, timeout and path validation tests used a mocked upstream.
- Docker image built and ran on Linux / Python 3.12 as UID 10001. A real SDK HTTP
  session saw three public catalogue tools, retrieved three series of at most
  30 minutes per episode and verified each via `get_title`. The temporary container
  and anonymous volume were removed after the check.
- Installed Hermes CLI help was inspected to verify the documented `mcp add`
  command. No Hermes configuration was changed.

The Docker build emitted a heuristic `SecretsUsedInArgOrEnv` warning for
`SERIESMATE_HTTP_AUTH=demo`. That value selects an authentication mode and contains
no credential. No secrets were supplied to the image build.

## Still required before public v0.1.0

- Connect and run the acceptance flow in actual Codex, Claude and Hermes clients;
  SDK protocol compatibility does not establish model/skill behavior.
- Provide HTTPS hosting or a supported private tunnel and register the actual
  ChatGPT custom MCP connection. Package its real registered mapping with the skill.
- For personal ChatGPT usage, configure an external OAuth provider and test
  discovery, registration, consent, refresh and reconnect in the intended account.
- Test TMDB against a user-provided key and confirm deployment attribution/terms.
- Run the prepared GitHub Actions workflow remotely, including Python 3.12/3.13/3.14.
  No remote CI run has been claimed.
- Review and publish the separate public repository, add sanitized demo media,
  and create the release tag only after the release checks pass.

No production data, live database connection, mobile app change, remote deployment,
public publication, client account configuration or release upload was performed.

## 2026-12-08: prepared Seriesmate catalogue bridge

- 37 Node tests passed, including the real-source MCP wire contract and a complete
  signed adapter-to-Edge request with mocked catalogue execution.
- The new backend RPC and four private helpers passed actual PostgreSQL 17 tests
  in disposable local Docker containers with synthetic records and the live-matched
  existing search baseline. Exclusions, conservative runtime, bigint identity,
  translation, candidate limits and backend-only grants were checked.
- Deno check, lint and format passed for the dependency-free Edge Function.
- The updated Worker bundle passed Wrangler dry-run validation with no new bindings.
- The user supplied live schema/grant/index inventory and bounded metadata coverage.
  No production migration, Edge deployment, secret setup or source switch was performed.
- The currently deployed MCP remains in seed mode until the user completes the
  SQL checkpoint and explicit backend/source setup.


## 2026-12-08: user-verified SQL backend

The user supplied a successful production SQL postcheck at 19:34:46Z. New RPC
body MD5 is `91593a12abc445aebdac5d4d6e919d3b`; the existing search body remains
`2645068775925c8520c6968bd59cf1a7`. Anonymous/authenticated execution is denied;
service_role and edge_function_caller execution is allowed. Three detail reads
returned `source: seriesmate`. The discovery result of 96 is candidate-pool-local.
This is user-supplied evidence, not an agent production query. Edge and Worker
activation remain pending. The configuration helper passed mocked success and
secret-upload failure checks; no real deployment commands were executed.


## 2026-12-08: Cloudflare connection regression

The user's deployed request failed at the connection stage. A local workerd test
with all outbound HTTP mocked reproduced the failure. Its exception identified
`redirect: error` as unsupported without the `fetch_redirect_error` compatibility
flag. Changing the Worker adapter to `redirect: manual` passed the same runtime
check; non-success responses, including redirects, remain rejected without following.
No additional compatibility flag or production query was used. Node mocks alone
had not caught this platform difference. Run the regression from `cloudflare/`:
`node scripts/check-bridge-runtime.mjs` (requires installed build dependencies).
The production result still requires user redeployment and verification.


## 2026-12-08: persistent shared backend quota

Prepared a SQLite Durable Object shared by all real-catalogue Worker instances and
hostnames, enforcing 30 admissions per rolling 60 seconds. Missing/unavailable quota
fails closed before Supabase. 43 Node tests passed. A local workerd test sent 40
concurrent calls through two Worker instances/hosts: exactly 30 reached mocked
backend HTTP, ten were denied, and exhaustion survived restart. No-bundle Wrangler
dry run recognized the binding. No production query, load test or deployment was
performed by the agent. Deployment and user verification remain pending. Direct
unsigned Edge invocation cost and Worker/DO ingress cost are not capped by this quota.
