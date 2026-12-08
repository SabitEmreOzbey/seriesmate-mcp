#!/usr/bin/env bash
set -euo pipefail
set +x
umask 077
script_dir="$(cd -- "$(dirname -- "$0")" && pwd)"
backend_dir="${1:-}"
if [[ -z "$backend_dir" || ! -f "$backend_dir/supabase/functions/mcp-catalog/index.ts" ]]; then
  echo "Usage: ./configure-catalogue.command /absolute/path/to/seriesmate-app"
  exit 1
fi
for tool in supabase npx openssl python3; do
  if ! command -v "$tool" >/dev/null 2>&1; then echo "Missing required command: $tool"; exit 1; fi
done
project_file="$backend_dir/supabase/.temp/project-ref"
if [[ ! -f "$project_file" ]]; then echo "The backend checkout must already be linked to the intended Supabase project."; exit 1; fi
project_ref="$(tr -d '\r\n' < "$project_file")"
if [[ ! "$project_ref" =~ ^[a-z0-9]{20}$ ]]; then echo "Invalid linked Supabase project reference."; exit 1; fi
python3 - "$script_dir" <<'PY'
import json,sys
from pathlib import Path
root=Path(sys.argv[1])
config=json.loads((root/'wrangler.jsonc').read_text())
if config.get('name') != 'seriesmate-mcp': raise SystemExit('Unexpected Worker target; stop and review configuration.')
bundle=root/'dist/seriesmate-mcp.js'
if not bundle.is_file() or 'SERIESMATE_CATALOG_URL' not in bundle.read_text():
    raise SystemExit('Missing updated catalogue bundle. Build the 0.2.0 Worker before configuring.')
PY
printf '\nConfiguring catalogue-only integration for Supabase project %s and Worker seriesmate-mcp.\n' "$project_ref"
printf 'This sets one shared signing secret, deploys only mcp-catalog, and activates the prepared Worker.\n'
printf 'No database migration, user data, billing/DNS permission or Supabase administrator-key transfer is involved.\n'
printf 'Run only after the SQL postcheck was verified. Do not use shell tracing or --debug.\n\n'
secret_dir="$(mktemp -d "${TMPDIR:-/tmp}/seriesmate-mcp-setup.XXXXXX")"
cleanup() {
  rm -f -- "$secret_dir/bridge.env"
  rmdir -- "$secret_dir" 2>/dev/null || true
}
trap cleanup EXIT
bridge_secret="$(openssl rand -hex 32)"
printf 'SERIESMATE_MCP_CATALOG_SECRET=%s\n' "$bridge_secret" > "$secret_dir/bridge.env"
printf '1/4: storing the signing secret in Supabase...\n'
(cd -- "$backend_dir" && supabase secrets set --project-ref "$project_ref" --env-file "$secret_dir/bridge.env")
printf '2/4: deploying the signed Edge Function...\n'
(cd -- "$backend_dir" && supabase functions deploy mcp-catalog --no-verify-jwt --project-ref "$project_ref")
printf '3/4: storing the same signing secret in Cloudflare...\n'
cd -- "$script_dir"
printf '%s' "$bridge_secret" | npx --yes wrangler@4.172.0 secret put SERIESMATE_MCP_CATALOG_SECRET --config wrangler.jsonc
unset bridge_secret
# Activate only after both secret stores and the Edge deployment have succeeded.
python3 - "$script_dir/wrangler.jsonc" "$project_ref" <<'PY'
import json,sys
from pathlib import Path
path=Path(sys.argv[1])
config=json.loads(path.read_text())
variables=config.setdefault('vars',{})
variables['SERIESMATE_SOURCE']='seriesmate'
variables['SERIESMATE_CATALOG_URL']=f'https://{sys.argv[2]}.supabase.co/functions/v1/mcp-catalog'
path.write_text(json.dumps(config,indent=2)+'\n')
PY
printf '4/4: publishing the configured Worker...\n'
npx --yes wrangler@4.172.0 deploy --no-bundle --config wrangler.jsonc
printf '\nSetup commands finished. No production catalogue query was sent by this script.\n'
printf 'Refresh the ChatGPT connection and verify a title with source=seriesmate.\n'
printf 'Do not paste secret values into chat. Share only success/error output.\n'
