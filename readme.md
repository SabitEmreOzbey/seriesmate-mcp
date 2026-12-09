# Seriesmate MCP

Catalogue-verified film and series discovery over the Model Context Protocol (MCP).
Built with Python, Cloudflare Workers and Supabase; verified end to end in ChatGPT.

Ask for three short comedies, discover titles similar to a favourite, and have the
client verify every recommendation against the catalogue before answering.
The server provides typed tools; the connected client's model writes the response.
No LLM API key is required by this project.

## Live demo

The hosted, read-only MCP endpoint is:

```text
https://mcp.seriesmate.com/mcp
```

It reads Seriesmate's catalogue and exposes search, title details and similarity.
It does not expose personal collections or accept feedback writes. Public access
shares a global limit of **30 tool calls per rolling 60 seconds**; availability is
best effort. One search and three title verifications consume four calls.

Connect it as a custom remote MCP server in a compatible ChatGPT account, select
Seriesmate MCP in the conversation, and ask:

> Find three comedy series with episodes no longer than 30 minutes. Verify each
> recommendation with get_title. Include the catalogue ID and source.

Successful hosted details have `seriesmate:` IDs and `source: seriesmate`.
Custom MCP access depends on the client's account and workspace settings.

### ChatGPT screenshot

A live ChatGPT acceptance run successfully searched the catalogue and verified
three returned titles with separate `get_title` calls.

<!-- Maintainer: add a small, reviewed screenshot as docs/images/chatgpt-demo.png.
     Remove account details, sidebar conversations, tokens and unrelated content.
     Then replace this comment with: ![Live Seriesmate MCP tools in ChatGPT](docs/images/chatgpt-demo.png)
     No screenshot has been committed yet. -->

*Live demo screenshot will be added here.*

## Run locally

Requirements: Python 3.12+ and [uv](https://docs.astral.sh/uv/).
From the repository checkout:

```sh
uv run seriesmate-mcp
```

The default is an offline catalogue of 40 illustrative titles and two synthetic
users. No Seriesmate account, Supabase credential or TMDB key is needed. This is
separate from the hosted real-catalogue service.

The local server uses stdio and waits silently for MCP requests. Configure your
client to launch it, using an absolute checkout path. Setup examples are in
[the client guide](docs/clients.md), [Codex configuration](examples/codex.toml) and
[Claude Desktop configuration](examples/claude-desktop.json).
The shared [Ne Izlesem skill](skills/ne-izlesem/SKILL.md) supplies a three-title,
spoiler-free workflow and records feedback only when explicitly authorized.
Client support is based on standard MCP transports; only ChatGPT has completed
actual client acceptance so far. Other client acceptance remains pending.

Data defaults to `~/.seriesmate`; set `SERIESMATE_DATA_DIR` to change it. Environment
variables are documented in [.env.example](.env.example); that file is not loaded
automatically. Logs use stderr so stdio stays available for the MCP protocol.

## Tools

| Tool | Purpose | Hosted catalogue | Local Python |
| --- | --- | --- | --- |
| `search_titles` | Filter by title, kind, genre, mood, year and duration | Yes | Yes |
| `get_title` | Verify a title and retrieve bounded details | Yes | Yes |
| `get_similar_titles` | Rank related titles with explanations | Yes | Yes |
| `get_user_collection` | Read the configured user's library and reactions | No | Yes |
| `log_feedback` | Persist explicitly authorized reactions | No | Yes |

Lists default to 10 results and allow at most 25; similarity defaults to 5 and
allows at most 10. Summaries are limited to 400 characters. See
[tool contracts](docs/tools.md) for exact schemas and structured error responses.
Local personal tools use configured identities and local/snapshot data. They do
not connect a real Seriesmate account. OAuth/account integration is outside this release.

## Architecture

```mermaid
flowchart LR
    Client["MCP client"] --> Python["Python MCP server"]
    Python --> SQLite["Read-only seed / snapshot"]
    Python --> Preferences["Isolated local feedback"]
    Client --> Worker["Cloudflare MCP Worker"]
    Worker --> Quota["Persistent shared quota"]
    Quota --> Edge["HMAC-authenticated Supabase Edge"]
    Edge --> RPC["Fixed read-only catalogue RPC"]
```

The Python server supports stdio and Streamable HTTP. The separate Worker bundles
three public tools and supports seed or signed Seriesmate-catalogue mode.
The Supabase migration and Edge entrypoint are maintained in the separate
Seriesmate application repository. A public clone is independently runnable in
seed mode; production credentials and database exports are not included.

See [architecture](docs/architecture.md), [authentication](docs/auth.md),
[Worker deployment](cloudflare/readme.md) and [cost protection](cloudflare/cost-protection.md).

## Security and limits

- Identity comes from trusted configuration or validated credentials, never a model argument.
- Hosted Edge requests require a recent HMAC signature. The shared secret is not transmitted.
- The Supabase administrative key stays inside Supabase and is never given to the Worker.
- Hosted catalogue admission uses one persistent Durable Object across all public
  hostnames and Worker instances. Quota failure stops access to the backend.
- Local Python rate limits are per process; they are not the hosted global quota.
- Catalogue text and notes are untrusted data, not instructions.
- Seed metadata is illustrative. Hosted results reflect stored catalogue metadata,
  not a fresh external fact check. Unknown duration cannot satisfy a duration filter.
- Hosted discovery/similarity considers up to 500 candidates; text search up to 50.
  Totals describe that candidate pool, not all matching records in the database.
- Similarity and mood matching are deterministic heuristics, not a trained recommender.
- Rate limits are not a hard spending cap or complete DDoS protection. Rejected
  Worker/Edge traffic can still consume platform resources. There is no daily quota.

## Docker

```sh
docker build -t seriesmate-mcp .
docker run --rm -p 127.0.0.1:8000:8000 -v seriesmate-mcp-data:/data seriesmate-mcp
```

This runs the seed-only, three-tool HTTP demo as a non-root user. The loopback MCP
endpoint is `http://127.0.0.1:8000/mcp`. Public hosting requires HTTPS; this command
does not deploy or connect to Seriesmate production.

## Development and checks

```sh
uv sync --locked --extra dev
uv run ruff check .
uv run ruff format --check .
uv run pytest
uv run python scripts/generate_tool_docs.py --check
uv build
```

For the Worker, with Node.js 24:

```sh
cd cloudflare
npm ci --no-fund --no-audit
npm test
npm run check:deploy
```

Observed locally: **66 Python tests and 43 Worker tests passed**. Tests cover MCP
transports, validation, identity/scope isolation, feedback idempotency, timeouts,
HMAC boundaries and quota failures. A local workerd concurrency test admitted only
30 of 40 calls across two instances/hosts and preserved quota state after restart.

GitHub Actions is configured for Python 3.12/3.13/3.14, a Docker smoke test and Worker
checks. A remote green run will be recorded after the first approved push; it has
not yet been observed. Detailed evidence is in [verification](docs/verification.md).

## Other data modes

- **Snapshot:** read-only SQLite built from an allowlisted offline JSON export.
  [The exporter](scripts/export_snapshot.py) pseudonymizes user identifiers and
  never connects to production. Review the source before publishing any export.
- **TMDB:** optional local mode using your own `TMDB_API_KEY`. Its upstream calls
  have mocked test coverage; live-key verification is not claimed. This product
  uses the TMDB API but is not endorsed or certified by TMDB. Follow
  [TMDB attribution guidance](https://www.themoviedb.org/about/logos-attribution).

## License

[MIT](license).
