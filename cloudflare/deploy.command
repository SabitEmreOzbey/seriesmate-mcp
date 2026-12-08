#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if ! command -v npx >/dev/null 2>&1; then
  echo "Node.js/npm is required. Install a supported Node.js LTS release, then retry."
  exit 1
fi
if [[ ! -f dist/seriesmate-mcp.js ]]; then
  echo "Missing compiled Worker. Run npm ci && npm run build first."
  exit 1
fi
printf '\nSeriesmate MCP: publishes the read-only seed demo to your Cloudflare account.\n'
printf 'No local tunnel, custom-domain change, database or secret is needed.\n\n'
npx --yes wrangler@4.172.0 login
npx --yes wrangler@4.172.0 deploy --no-bundle --config wrangler.jsonc
printf '\nDeployment command finished. Copy the HTTPS workers.dev URL above and append /mcp.\n'
