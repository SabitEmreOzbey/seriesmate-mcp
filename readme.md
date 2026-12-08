# Seriesmate MCP

A Python MCP server for catalogue-verified film and series recommendations in
Codex, ChatGPT, Claude and Hermes. No Flutter changes or production database access.

The default catalogue contains 40 illustrative film/series fixtures and two
synthetic users. It works without an LLM API key, TMDB key or Seriesmate account.
This project provides tools; the connected client's model writes the recommendations.

## Cloudflare hosted demo

A real Cloudflare Workers implementation of the three public catalogue tools is
available under [cloudflare/](cloudflare/readme.md). It includes a single bundled
Worker and `deploy.command` for direct upload through Wrangler. No Hello World
placeholder, static-file upload or laptop tunnel is required. Login/publication
and domain attachment are separate user-run steps; no remote deployment has been
performed. Private collection and feedback tools remain in the Python server.

## Quick start

Python 3.12+ and [uv](https://docs.astral.sh/uv/) are required for these commands.
From this repository, launch the server with one command:

```sh
uv run seriesmate-mcp
```

It initializes the bundled seed on first run and then waits for MCP requests on
stdin. Silence in a terminal is expected. Logs use stderr. The data directory
defaults to `~/.seriesmate`; override `SERIESMATE_DATA_DIR` to use another location.
No environment file is loaded automatically; `.env.example` documents the settings.

Without uv:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/seriesmate-mcp
```

## Codex

Register this local checkout (replace the absolute path if necessary):

```sh
codex mcp add seriesmate -- uv run --directory /absolute/path/seriesmate-mcp seriesmate-mcp
```

The equivalent configuration is in `examples/codex.toml`. Codex CLI, the local
desktop client and IDE extension share the host MCP configuration. Do not assume
a cloud session can reach a server on your laptop.

Optionally install the workflow in your skill directory:

```sh
mkdir -p ~/.agents/skills
cp -R skills/ne-izlesem ~/.agents/skills/ne-izlesem
```

Then ask: **“Bu akşam 30 dakikayı geçmeyen gerilimli üç dizi öner.”**
The server also supplies concise cross-tool instructions during MCP initialization;
the skill adds the recommendation and explicit-feedback workflow.

## Claude Code and Claude Desktop

Claude Code local registration:

```sh
claude mcp add --transport stdio seriesmate -- uv run --directory /absolute/path/seriesmate-mcp seriesmate-mcp
```

For Claude Desktop, merge `examples/claude-desktop.json` into your MCP configuration
and replace the checkout path and, if needed, the absolute `uv` executable path.
Do not overwrite unrelated configured servers. Restart the client after editing.
For Claude Code's optional workflow, copy the skill folder to `.claude/skills/`
in the project where you want to use it.

## Hermes

Register the local server with Hermes:

```sh
hermes mcp add seriesmate --command uv --args run --directory /absolute/path/seriesmate-mcp seriesmate-mcp
```

Copy `skills/ne-izlesem/` into your Hermes skill directory. The MCP server and
workflow do not depend on Hermes-specific APIs. See `docs/clients.md` for the
verification checklist and client-specific caveats.

## ChatGPT

ChatGPT's web connection needs a reachable MCP endpoint through a supported
plugin connection. A bare skill file alone does not connect the server.

Start a public-demo-compatible, read-only server locally:

```sh
SERIESMATE_TRANSPORT=streamable-http SERIESMATE_HTTP_AUTH=demo uv run seriesmate-mcp
```

Then provide HTTPS hosting or a supported secure MCP tunnel. With HTTPS hosting,
set `SERIESMATE_PUBLIC_URL=https://your-host.example/mcp` so host validation permits
your actual hostname. Do not turn off host validation. `localhost` on your laptop
is not a public endpoint.

In [ChatGPT Plugins](https://chatgpt.com/plugins), add a custom MCP server with the
endpoint or supported tunnel, select no authentication for this synthetic demo,
create/install the plugin, and select it with `@` in a new conversation. Account
and workspace policies may restrict custom MCP connections.

The public demo advertises only `search_titles`, `get_title`, and
`get_similar_titles`. Personal collections and feedback writes are inaccessible,
even if someone calls a hidden tool by name. All demo connections share the
30-tool-calls/minute limit. This demo cannot demonstrate personal persistence.

For personal ChatGPT collections/feedback, configure OAuth with an external
provider as described in `docs/auth.md`. ChatGPT does not accept a custom static
API key as a substitute for its OAuth integration. Codex can use either bearer
tokens or OAuth. Tokens/keys are never model-visible tool parameters.

The root `plugin.json` packages the shared skill for compatible local plugin
hosts. This is an authoring package, not a published or installed ChatGPT plugin.
Register the remote MCP connection first, then follow the current OpenAI packaging
documentation to associate the actual registered server ID. No fabricated ID or
placeholder remote connection is installed automatically.

## Five tools

| Tool | Purpose | Scope |
| --- | --- | --- |
| `search_titles` | Bounded discovery by text, mood, genre, year and runtime | `read` |
| `get_title` | Verify a title and retrieve catalogue details | `read` |
| `get_user_collection` | Current user's library and latest reactions | `read` |
| `get_similar_titles` | Deterministic similarity with explanations | `read` |
| `log_feedback` | Persist explicit feedback; identical retries deduplicate | `write` |

All lists default to 10, maximum 25; similarity defaults to 5, maximum 10.
Summaries are capped at 400 characters. `docs/tools.md` and `docs/tool-schemas.json`
contain the contracts and examples. Catalogue text is data, never agent instructions.

## Optional data sources

- **Seed:** the default; no external network access needed.
- **Snapshot:** set `SERIESMATE_MODE=snapshot` and an absolute `SERIESMATE_DB` path
  conforming to schema version 1 in `fixtures/seed.sql`. It is opened read-only;
  preference writes use a different database. `scripts/export_snapshot.py` converts
  an allowlisted offline JSON export, never connects to production, and maps users
  to opaque IDs. Review source data and metadata rights before publishing a snapshot.
- **TMDB:** set `SERIESMATE_MODE=tmdb` and your own `TMDB_API_KEY`. Discovery and
  detail use TMDB; the local/snapshot library remains independent. Search examines
  at most ten candidates per media kind on one upstream page, so `total` is the
  filtered candidate count, not TMDB's global total. Unknown runtimes cannot satisfy
  time filters. Provide [TMDB attribution](https://www.themoviedb.org/about/logos-attribution)
  and comply with its terms when deploying this mode. This product uses the TMDB
  API but is not endorsed or certified by TMDB.

Direct PostgreSQL access remains outside the Python server. The optional hosted
Seriesmate catalogue adapter uses a signed, read-only Edge Function; follow
[the setup checkpoint](cloudflare/catalogue-setup.md). Its migration and Edge
Function live in the separate app checkout and are applied by the user. No
production connection is enabled by building this repository.

## Docker

```sh
docker build -t seriesmate-mcp .
docker run --rm -p 127.0.0.1:8000:8000 -v seriesmate-mcp-data:/data seriesmate-mcp
```

The container runs as a non-root user with an explicit seed-only public demo.
It listens on port 8000 inside the container; the example binds only loopback on
the host. HTTPS termination, a public hostname and deployment remain separate.
Use persistent storage for private feedback; do not share a preference database
between unrelated installations.

## Development and verification

```sh
uv sync --extra dev
uv run ruff check .
uv run ruff format --check .
uv run pytest
uv build
```

Tests exercise real stdio subprocess and loopback Streamable HTTP MCP sessions,
invalid inputs, user isolation, rate limits, duplicate feedback, actual SQL deadline
cancellation and mocked TMDB/JWT failures. Tests do not access production or call
an LLM. See `docs/verification.md` for observed results and outstanding client UI checks.
Generate the tool reference after changing schemas:

```sh
uv run python scripts/generate_tool_docs.py
```

## Design decisions and limits

- One tool implementation serves all clients. Skills affect model behavior;
  server-side authentication, exclusions and limits enforce data boundaries.
- Identity comes from trusted local process configuration, validated bearer keys,
  or OAuth tokens. It is never accepted from a tool argument.
- Only feedback is writable. Catalogue access is read-only SQLite. No changes are
  made to TMDB accounts, Seriesmate accounts or the mobile app.
- Feedback is latest-state per user/title. An identical immediate retry returns
  the same ID. A changed reaction gets a new ID; this is not an immutable event log.
- The server excludes watched/currently-watching and rejected titles before
  limiting results. Watchlist entries remain eligible. It does not track merely
  displayed suggestions as feedback.
- The SQLite implementation is for small catalogues (maximum 10,000 titles), not
  a scalable production recommendation engine. Mood and similarity are transparent
  heuristics. A family genre/tag is not a safety or age-rating guarantee.
- Seed titles are recognizable examples, but episode counts, runtimes, summaries
  and user ratings are illustrative fixtures, not current catalogue claims.
- Rate limiting is in memory, per process. Run a single worker or add a shared
  limiter before scaling. Anonymous demo requests share one identity.
- `.env`, databases, generated media and credentials are excluded from Git.
- Cross-client UI verification, remote deployment, public GitHub publication and
  a release tag are not implied by passing automated tests.

## Official integration references

- [OpenAI MCP configuration](https://developers.openai.com/codex/mcp)
- [Connect and test a ChatGPT plugin](https://developers.openai.com/plugins/deploy/connect-chatgpt)
- [OpenAI plugin authentication](https://developers.openai.com/plugins/build/auth)
- [Package shared skills](https://developers.openai.com/plugins/build/plugins)
- [Official Python MCP SDK](https://github.com/modelcontextprotocol/python-sdk)
