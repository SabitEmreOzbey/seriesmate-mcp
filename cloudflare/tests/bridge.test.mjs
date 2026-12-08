import { test } from 'node:test';
import assert from 'node:assert/strict';
import { signRequest, verifyRequest } from '../src/bridge/signing.mjs';
import { parseInput } from '../src/bridge/inputs.mjs';
import { createHandler } from '../src/bridge/handler.mjs';
import { createSeriesmateProvider } from '../src/bridge/backend.mjs';
import { providerFor } from '../src/worker.mjs';
const secret = '11'.repeat(32); // synthetic test key, never a deployment credential
const url = 'https://example-project.supabase.co/functions/v1/mcp-catalog';
const title = { id: 'seriesmate:9223372036854775807', name: 'Verified title', kind: 'series',
  year: 2020, runtime: 25, genres: ['comedy'], summary: 'Catalogue summary',
  tags: [], seasons: 2, episodes: 20, source: 'seriesmate' };
const env = { SERIESMATE_SOURCE: 'seriesmate', SERIESMATE_CATALOG_URL: url,
  SERIESMATE_MCP_CATALOG_SECRET: secret };
async function request(body, clock) {
  return new Request(url, { method: 'POST', headers: { 'Content-Type': 'application/json',
    ...await signRequest(secret, body, clock) }, body });
}

test('signatures cover exact payload, key and timestamp window', async () => {
  const now = () => 1_800_000_000_000;
  const headers = new Headers(await signRequest(secret, '{}', now));
  assert.ok(await verifyRequest(secret, headers, '{}', now));
  assert.equal(await verifyRequest(secret, headers, '{"operation":"get_title"}', now), false);
  assert.equal(await verifyRequest('22'.repeat(32), headers, '{}', now), false);
  assert.equal(await verifyRequest(secret, headers, '{}', () => now() + 61_000), false);
});

test('a valid request traverses Worker adapter and signed Edge boundary', async () => {
  const calls = [];
  const edge = createHandler({ secret, execute: async (operation, args) => {
    calls.push({ operation, args });
    return { ok: true, title: { ...title, raw_tmdb_payload: { private: 'must-not-leave' } } };
  } });
  const provider = createSeriesmateProvider(env, async (endpoint, options) => {
    assert.equal(endpoint, url);
    assert.equal(options.redirect, 'manual');
    assert.ok(!Object.hasOwn(options.headers, 'Authorization'));
    assert.ok(!JSON.stringify(options.headers).includes(secret));
    return edge(new Request(endpoint, options));
  });
  const result = await provider.invoke('get_title', { title_id: title.id });
  assert.ok(result.ok);
  assert.equal(result.title.id, title.id);
  assert.equal(result.title.source, 'seriesmate');
  assert.ok(!JSON.stringify(result).includes('must-not-leave'));
  assert.equal(calls.length, 1);
  assert.equal(calls[0].operation, 'get_title');
});

test('Edge rejects absent auth, tampering, browser requests and same-isolate replay', async () => {
  let calls = 0;
  const edge = createHandler({ secret, execute: async () => { calls++; return { ok: true }; } });
  const body = JSON.stringify({ operation: 'get_title', arguments: { title_id: title.id } });
  const unsigned = await edge(new Request(url, { method: 'POST', headers: {
    'Content-Type': 'application/json' }, body }));
  assert.equal(unsigned.status, 401);
  const signed = await request(body);
  const replay = signed.clone();
  assert.equal((await edge(signed)).status, 200);
  assert.equal((await edge(replay)).status, 401);
  const tampered = await request(body);
  assert.equal((await edge(new Request(url, { method: 'POST', headers: tampered.headers,
    body: body.replace('get_title', 'log_feedback') }))).status, 401);
  const browser = await request(body);
  browser.headers.set('Origin', 'https://chatgpt.com');
  assert.equal((await edge(browser)).status, 403);
  assert.equal(calls, 1);
});

test('valid signatures cannot choose RPCs, SQL, users or write actions', async () => {
  let calls = 0;
  const edge = createHandler({ secret, execute: async () => { calls++; return {}; } });
  for (const payload of [
    { operation: 'log_feedback', arguments: {} },
    { operation: 'get_title', arguments: { title_id: title.id, user_id: 'other' } },
    { operation: 'get_title', arguments: { title_id: title.id }, rpc: 'cache_content_items' },
    { operation: 'get_title', arguments: { title_id: "seriesmate:1;DROP TABLE users" } },
  ]) {
    assert.equal((await edge(await request(JSON.stringify(payload)))).status, 400);
  }
  assert.equal(calls, 0);
});

test('oversized payloads, missing configuration and upstream failures fail closed', async () => {
  const edge = createHandler({ secret, execute: async () => { throw new Error('private-secret'); } });
  const oversized = await request('x'.repeat(8193));
  assert.equal((await edge(oversized)).status, 413);
  const response = await edge(await request(JSON.stringify({ operation: 'get_title', arguments: { title_id: title.id } })));
  assert.equal(response.status, 502);
  assert.ok(!(await response.text()).includes('private-secret'));
  const missing = createHandler({ secret: '', execute: async () => { throw new Error('should not run'); } });
  assert.equal((await missing(await request('{}'))).status, 503);
});

test('live source never falls back to seed or follows attacker URLs', async () => {
  const provider = providerFor({ SERIESMATE_SOURCE: 'seriesmate' });
  assert.equal(provider.source, 'seriesmate');
  assert.equal((await provider.invoke('get_title', { title_id: 'seed:003' })).error_code, 'invalid_input');
  assert.equal((await provider.invoke('get_title', { title_id: title.id })).error_code, 'upstream_error');
  const malicious = createSeriesmateProvider({ ...env,
    SERIESMATE_CATALOG_URL: 'https://evil.example/functions/v1/mcp-catalog' }, () => {
      throw new Error('Network must not be used');
    });
  assert.equal(malicious.configured, false);
  assert.equal((await malicious.invoke('get_title', { title_id: title.id })).error_code, 'upstream_error');
});

test('wrong title, oversized list, unknown source and raw upstream errors are not forwarded', async () => {
  for (const body of [
    { ok: true, title: { ...title, id: 'seriesmate:1' } },
    { ok: true, title: { ...title, source: 'seed' } },
    { ok: true, title: { ...title, summary: 'x'.repeat(401) } },
    { ok: false, error_code: 'private-error', message: secret },
  ]) {
    const provider = createSeriesmateProvider(env, async () => Response.json(body));
    const result = await provider.invoke('get_title', { title_id: title.id });
    assert.equal(result.ok, false);
    assert.ok(!JSON.stringify(result).includes(secret));
  }
  const provider = createSeriesmateProvider(env, async () => Response.json({ ok: true,
    items: [title, title], total: 2 }));
  assert.equal((await provider.invoke('search_titles', { limit: 1 })).ok, false);
});

test('timeouts and rate limits remain retryable without retry storms', async () => {
  let count = 0;
  const provider = createSeriesmateProvider(env, async () => { count++;
    throw new DOMException('private URL', 'TimeoutError'); });
  const result = await provider.invoke('get_title', { title_id: title.id });
  assert.equal(result.error_code, 'timeout');
  assert.equal(result.retryable, true);
  assert.equal(count, 1);
  const limited = createSeriesmateProvider(env, async () => new Response('', { status: 429 }));
  assert.equal((await limited.invoke('get_title', { title_id: title.id })).error_code, 'rate_limited');
});

test('bigint identity and live input limits are enforced before any network request', () => {
  assert.ok(parseInput('get_title', { title_id: title.id }));
  assert.equal(parseInput('get_title', { title_id: 'seriesmate:9223372036854775808' }), null);
  assert.equal(parseInput('search_titles', { query: 'x'.repeat(101) }), null);
  assert.equal(parseInput('search_titles', { limit: null }), null);
});

test('real catalogue provider retains MCP wire contracts and bounded source descriptions', async () => {
  const { createMcpHandler } = await import('agents/mcp/server');
  const { createServer } = await import('../src/worker.mjs');
  const edge = createHandler({ secret, execute: async operation => operation === 'get_title'
    ? { ok: true, title } : { ok: true, items: [title], total: 1 } });
  const provider = createSeriesmateProvider(env,
    (endpoint, options) => edge(new Request(endpoint, options)));
  const handle = createMcpHandler(() => createServer(() => true, provider), {
    allowedHostnames: ['mcp.seriesmate.com'],
  });
  async function rpc(method, params) {
    const response = await handle(new Request('https://mcp.seriesmate.com/mcp', {
      method: 'POST', headers: { Host: 'mcp.seriesmate.com', 'Content-Type': 'application/json',
        Accept: 'application/json, text/event-stream', 'MCP-Protocol-Version': '2025-03-26' },
      body: JSON.stringify({ jsonrpc: '2.0', id: 1, method, params }),
    }), {}, { waitUntil() {} });
    const text = await response.text();
    return response.headers.get('content-type')?.includes('text/event-stream')
      ? JSON.parse(text.split('\n').find(line => line.startsWith('data: ')).slice(6)) : JSON.parse(text);
  }
  const initialized = await rpc('initialize', { protocolVersion: '2025-03-26',
    capabilities: {}, clientInfo: { name: 'bridge-test', version: '1' } });
  assert.match(initialized.result.instructions, /cached public catalogue/);
  assert.ok(!initialized.result.instructions.includes('illustrative'));
  const listed = await rpc('tools/list', {});
  assert.equal(listed.result.tools.length, 3);
  assert.equal(listed.result.tools.find(t => t.name === 'search_titles').inputSchema.properties.query.maxLength, 100);
  const detail = await rpc('tools/call', { name: 'get_title', arguments: { title_id: title.id } });
  assert.equal(detail.result.structuredContent.title.source, 'seriesmate');
  assert.equal(detail.result.structuredContent.title.id, title.id);
  const invalid = await rpc('tools/call', { name: 'get_title', arguments: { title_id: 'seed:003' } });
  assert.equal(invalid.result.isError, true);
});


test('diagnostic stages reveal no upstream values or credentials', async () => {
  for (const [fetcher, stage] of [
    [async () => { throw new Error(secret); }, 'connection'],
    [async () => new Response('not-json-' + secret), 'response_json'],
    [async () => Response.json({ secret }), 'response_schema'],
  ]) {
    const result = await createSeriesmateProvider(env, fetcher).invoke('search_titles', { limit: 3 });
    assert.equal(result.message, `Catalogue bridge failed at ${stage}`);
    assert.ok(!JSON.stringify(result).includes(secret));
  }
});


test('redirect responses are rejected without following them', async () => {
  let calls = 0;
  const provider = createSeriesmateProvider(env, async (_, options) => {
    calls++;
    assert.equal(options.redirect, 'manual');
    return new Response(null, { status: 302, headers: { Location: 'https://evil.example' } });
  });
  const result = await provider.invoke('search_titles', { limit: 3 });
  assert.equal(result.ok, false);
  assert.equal(calls, 1);
});
