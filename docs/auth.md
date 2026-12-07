# Identity and authorization

Local stdio trusts the process owner and `SERIESMATE_LOCAL_USER` configuration.
Default `u_demo_1` is a synthetic fixture user. A local user who can edit server
configuration can choose a different local identity; this is not a multi-tenant
security boundary. Tool arguments cannot select a user.

HTTP refuses to start without an explicitly chosen usable authentication mode.

## Demo

`SERIESMATE_HTTP_AUTH=demo` is permitted only with the bundled seed catalogue.
It exposes three catalogue tools, blocks library reads and feedback writes, and
uses one globally shared in-process rate limit. This mode is appropriate for
ChatGPT integration testing with synthetic data and no authentication.

## Bearer

For trusted Codex or another MCP client that supports static bearer tokens:

```sh
export SERIESMATE_TRANSPORT=streamable-http
export SERIESMATE_API_KEYS='{"generate-a-random-secret":{"user_id":"u_demo_1","scopes":["read","write"]}}'
uv run seriesmate-mcp
```

Generate an actual random secret locally. Do not copy a sample value into a public
deployment. Send `Authorization: Bearer ...`. Keys map to identities and scopes;
rotating keys for the same user does not reset their per-user rate limit. The
server returns 401 for absent/invalid keys. A valid read-only identity gets
`forbidden` for a feedback write. Plain HTTP is for loopback only; deploy behind HTTPS.

## OAuth resource server

For private user data in ChatGPT, use an established external OAuth provider.
This project is a resource server, not a new identity provider or token issuer.

Required settings:

```text
SERIESMATE_TRANSPORT=streamable-http
SERIESMATE_HTTP_AUTH=oauth
SERIESMATE_OAUTH_ISSUER=https://identity.example.com/
SERIESMATE_OAUTH_JWKS_URL=https://identity.example.com/.well-known/jwks.json
SERIESMATE_OAUTH_AUDIENCE=https://mcp.example.com/mcp
SERIESMATE_PUBLIC_URL=https://mcp.example.com/mcp
```

The provider must support MCP authorization discovery, authorization code with
PKCE S256, suitable client registration (CIMD or DCR, or supported preregistration),
the exact callbacks displayed by the client, and resource/audience-bound access
tokens. Configure consent for `read` and optional `write`. The MCP SDK publishes
protected-resource metadata and challenges unauthorized requests. The configured
issuer must publish its own authorization-server metadata.

The verifier accepts RS256 JWT access tokens only. It verifies signature, issuer,
audience, required `exp`, `iat`, `sub` claims and `nbf` when present. Only `read`
and `write` scopes are retained. The JWKS URL comes from trusted configuration,
never the submitted token. JWKS fetching is bounded and off the async event loop.
It requires `read` for an HTTP session and independently requires `write` for
feedback. Opaque access tokens and non-RS256 providers require another verifier.

External subject values never become a local library user ID directly. Unmapped
subjects receive a SHA-256 identity namespaced by issuer; this has an empty local
library and can store its own feedback. To bind existing imported collections,
configure an explicit admin-controlled map:

```text
SERIESMATE_SUBJECT_USERS={"verified-provider-subject":"u_demo_1"}
```

The issuer is fixed per running server. Never populate this map from model or
HTTP tool arguments. Users sharing the same mapped ID share library/preferences
by design. Store preferences on persistent, access-controlled storage.

This implementation has automated JWT validation and discovery tests. A real
provider consent flow must still be tested against each intended client before
claiming private remote compatibility. See the current
[OpenAI authentication guide](https://developers.openai.com/plugins/build/auth).
