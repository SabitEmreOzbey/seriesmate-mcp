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
printf '\nSeriesmate MCP: publishes the configured read-only catalogue Worker to your Cloudflare account.\n'
printf 'Requests: account read, user read, Worker scripts write; refresh access is added by Wrangler.\n'
printf 'Worker script access is account-wide, not restricted to this one Worker.\n'
printf 'No billing, DNS, routes, KV, R2 or D1 permissions are requested by this script.\n'
printf 'Review the browser permissions before authorizing; credentials use the OS keychain.\n\n'
# Request only account discovery, user identity and Worker script deployment.
# Wrangler also requests offline_access (refresh tokens) automatically.
# Keep credentials in the OS keychain rather than the default plaintext file.
npx --yes wrangler@4.172.0 login --use-keyring \
  --scopes account:read user:read workers_scripts:write
npx --yes wrangler@4.172.0 deploy --no-bundle --config wrangler.jsonc
printf '\nDeployment command finished. Copy the HTTPS workers.dev URL above and append /mcp.\n'
