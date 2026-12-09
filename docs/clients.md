# Client compatibility and acceptance checks

| Client/surface | Connection | Workflow | Automated evidence | Manual acceptance |
| --- | --- | --- | --- | --- |
| Codex local CLI / desktop / IDE host | stdio, HTTP bearer or OAuth | Initialization guidance plus optional shared skill | Real stdio and HTTP SDK sessions | Pending actual client session |
| ChatGPT remote plugin | HTTPS HTTP or supported secure tunnel | Initialization guidance; bundle skill in a configured plugin | Anonymous HTTP and OAuth metadata/JWT tests | User-verified hosted catalogue search and three detail calls; quota-enabled deployment verified |
| Claude Code / Desktop | Local stdio config | Initialization guidance; Code can install shared skill | Real stdio SDK session | Pending actual client session |
| Hermes | Local stdio registration | Initialization guidance plus shared skill | Real stdio SDK session | Pending actual client session |

A standards-compliant SDK test proves protocol behavior, not every client's model
choices, UI, OAuth consent or skill installation. Do not mark these manual rows
complete without observing them. Desktop Claude's MCP configuration and skill
installation are separate capabilities; copying a skill is not an MCP connection.

Use the same acceptance scenario in each client:

1. Connect the server and inspect the tool list. Authenticated clients see five;
   anonymous demo sees three.
2. Ask “Bu akşam 30 dakikayı geçmeyen gerilimli üç dizi öner.”
3. Confirm `search_titles` filters and three `get_title` verifications appear in
   the tool trace. Each result must satisfy runtime/type constraints.
4. For authenticated sessions, say “İlk öneriyi tekrar önerme, bunu kaydet.”
   Confirm exactly the intended title receives a `rejected` write.
5. Repeat discovery and verify that title is absent; reconnect and verify
   persistence. For anonymous demo, confirm the client reports writes unavailable.
6. With a read-only key, verify feedback is denied. Change to a different synthetic
   user and confirm libraries and feedback remain isolated.
7. Save sanitized tool traces; do not include keys, personal notes or tokens.

Local commands in the README and examples are templates; replace absolute paths.
No client configuration or user skill directory is modified automatically by
building or testing this repository.

Current official OpenAI setup:
[Codex MCP](https://developers.openai.com/codex/mcp),
[ChatGPT custom connection](https://developers.openai.com/plugins/deploy/connect-chatgpt),
[shared skill packaging](https://developers.openai.com/plugins/build/plugins).
