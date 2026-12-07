# Architecture

```text
Codex / ChatGPT / Claude / Hermes
            | MCP stdio or Streamable HTTP
            v
server.py (schemas, annotations, initialization guidance)
            | trusted AuthContext; no model-supplied user ID
            v
tools.py (scopes, validation, budgets, exclusions, safe errors)
      |                      |                  |
read-only SQLite        prefs.py             tmdb.py (optional)
(seed/snapshot)        per-user SQLite       bounded HTTP catalogue reads
```

All five tools share one implementation and the same flat JSON input contracts.
Pydantic rejects extra fields, invalid enums and out-of-range limits. Input errors
are normalized before business logic. Structured result schemas and read/write
annotations are advertised over MCP. The FastMCP public `list_tools` and
`call_tool` handlers are specialized to preserve a uniform error envelope.

SQLite opens a fresh read-only, query-only connection per operation. A progress
handler enforces the query deadline; a lock may receive one 50 ms backoff retry
within the same deadline. SQL values are bound parameters. Search currently loads
a bounded small catalogue and filters deterministically, making the ranking easy
to test and inspect. More than 10,000 titles is rejected rather than silently
claiming complete search results.

Preferences live in another database. A transaction serializes writes and gives
immediate identical retries the same feedback ID. The primary key is
`(user_id,title_id)`; the current reaction replaces older reactions. No user's
feedback is exposed through another user's collection response. The search and
similarity layers enforce watched/rejected exclusions before truncation.

Default list budget: 10 entries, maximum 25. Similarity: 5 entries, maximum 10.
Each synopsis is at most 400 characters. Library responses include at most 25
latest feedback records. There are no images, full season episode arrays or
unbounded synopsis responses. Every output field has a documented schema.

HTTP is stateless at the MCP session layer. Bearer auth uses request-local
context variables; OAuth uses SDK auth context and a JWT verifier. Demo uses one
read-only anonymous identity and hides personal tools. Host/origin validation
stays enabled; a deployed public URL adds only its configured host/origin.
Deployment proxies must preserve the relevant headers and handle HTTPS.

The model can follow the shared skill, but identity, scopes, bounds and catalogue
exclusions are enforced server-side. Catalogue data and user notes are untrusted
content. No LLM API call or hidden third-party data upload is part of the server.
