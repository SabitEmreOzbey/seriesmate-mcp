import assert from 'node:assert/strict';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { build } from 'esbuild';
import { Miniflare, convertV4MiniflareOptions } from 'miniflare';

const bundle = await build({stdin:{contents:`
export {CatalogueQuota} from './src/catalogue-quota.mjs';
import {createGlobalLimiter} from './src/quota.mjs';
import {providerFor} from './src/worker.mjs';
export default {async fetch(request,env){
  if(!await createGlobalLimiter(env)()) return Response.json({ok:false,error_code:'rate_limited'});
  return Response.json(await providerFor(env).invoke('search_titles',{kind:'series',limit:3}));
}};`,resolveDir:process.cwd()},bundle:true,write:false,format:'esm',platform:'browser',external:['cloudflare:*','node:*']});
const script=bundle.outputFiles[0].text;
const persist = await mkdtemp(join(tmpdir(), 'seriesmate-quota-'));
let backendCalls = 0;
function options() {
  return convertV4MiniflareOptions({
    resourcePersistencePath: persist,
    workers: ['primary', 'secondary'].map(name => ({
      name, routes: [name === 'primary' ? 'mcp.seriesmate.com/*' : 'seriesmate-mcp.example.workers.dev/*'], modules: true, script, compatibilityDate: '2026-12-08',
      compatibilityFlags: ['nodejs_compat'],
      durableObjects: { CATALOGUE_QUOTA: { className: 'CatalogueQuota', scriptName: 'primary', useSQLite: true } },
      bindings: {
        SERIESMATE_SOURCE: 'seriesmate',
        SERIESMATE_CATALOG_URL: 'https://example-project.supabase.co/functions/v1/mcp-catalog',
        SERIESMATE_MCP_CATALOG_SECRET: '11'.repeat(32),
      },
      outboundService: async request => {
        assert.equal(request.url, 'https://example-project.supabase.co/functions/v1/mcp-catalog');
        backendCalls++;
        return Response.json({ ok: true, items: [], total: 0 });
      },
    })),
  });
}
async function call(worker, hostname, id) {
  const response = await worker.dispatchFetch(`https://${hostname}/mcp`, {
    method: 'POST', headers: { Host: hostname, 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream' },
    body: JSON.stringify({ jsonrpc: '2.0', id, method: 'tools/call',
      params: { name: 'search_titles', arguments: { kind: 'series', limit: 3 } } }),
  });
  return response.json();
}
let mf;
try {
  mf = new Miniflare(options());
  const workers = [mf, mf];
  const results = await Promise.all(Array.from({ length: 40 }, (_, i) =>
    call(workers[i % 2], i % 2 ? 'seriesmate-mcp.example.workers.dev' : 'mcp.seriesmate.com', i + 1)));
  assert.equal(results.filter(result => result.ok).length, 30);
  assert.equal(results.filter(result => result.error_code === 'rate_limited').length, 10);
  assert.equal(backendCalls, 30);
  await mf.dispose();
  mf = new Miniflare(options());
  const restarted = mf;
  const result = await call(restarted, 'mcp.seriesmate.com', 41);
  assert.equal(result.error_code, 'rate_limited');
  assert.equal(backendCalls, 30);
  console.log('PASS: 40 concurrent calls across two isolates/hosts allow only 30 backend calls; quota survives restart');
} finally {
  if (mf) await mf.dispose();
  await rm(persist, { recursive: true, force: true });
}
