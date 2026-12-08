import { test } from 'node:test';
import assert from 'node:assert/strict';
import worker, { createLimiter, allowedHost } from '../src/worker.mjs';

const endpoint = 'https://mcp.seriesmate.com/mcp';
const context = { waitUntil() {}, passThroughOnException() {} };
async function rpc(method, params = {}, id = 1) {
  const response = await worker.fetch(new Request(endpoint, {
    method: 'POST', headers: { 'Content-Type': 'application/json',
      Host: new URL(endpoint).host, Accept: 'application/json, text/event-stream', 'MCP-Protocol-Version': '2025-03-26' },
    body: JSON.stringify({ jsonrpc: '2.0', id, method, params }),
  }), {}, context);
  const text = await response.text();
  const body = response.headers.get('content-type')?.includes('text/event-stream')
    ? JSON.parse(text.split('\n').find(line => line.startsWith('data: ')).slice(6))
    : JSON.parse(text);
  return { response, body };
}

test('MCP legacy initialize, tools/list and verified recommendations', async () => {
  const init = await rpc('initialize', { protocolVersion: '2025-03-26', capabilities: {},
    clientInfo: { name: 'seriesmate-test', version: '1.0.0' } });
  assert.equal(init.response.status, 200);
  assert.equal(init.body.result.serverInfo.name, 'seriesmate-mcp');
  assert.match(init.body.result.instructions, /illustrative/);
  const listed = await rpc('tools/list');
  assert.deepEqual(listed.body.result.tools.map(t => t.name).sort(),
    ['get_similar_titles', 'get_title', 'search_titles']);
  assert.ok(listed.body.result.tools.every(t => t.annotations.readOnlyHint));
  const search = await rpc('tools/call', { name: 'search_titles', arguments: {
    mood: 'gerilimli', kind: 'series', max_runtime: 30, limit: 3,
  } });
  assert.equal(search.body.result.isError, false);
  assert.equal(search.body.result.structuredContent.items.length, 3);
  for (const title of search.body.result.structuredContent.items) {
    const verified = await rpc('tools/call', { name: 'get_title', arguments: { title_id: title.id } });
    assert.equal(verified.body.result.structuredContent.title.id, title.id);
  }
});

test('invalid inputs retain domain envelope on the wire', async () => {
  const result = await rpc('tools/call', { name: 'search_titles', arguments: { limit: 100 } });
  assert.equal(result.body.result.isError, true);
  assert.equal(result.body.result.structuredContent.error_code, 'invalid_input');
  const hidden = await rpc('tools/call', { name: 'log_feedback', arguments: {} });
  assert.equal(hidden.body.result.isError, true);
  assert.equal(hidden.body.result.structuredContent.error_code, 'not_found');
});

test('host allowlist covers the named Worker and chosen custom domain only', () => {
  assert.ok(allowedHost('seriesmate-mcp.emreozbey.dev'));
  assert.ok(allowedHost('mcp.seriesmate.com'));
  assert.ok(!allowedHost('mcp.seriesmate.com.attacker.example'));
  assert.ok(allowedHost('seriesmate-mcp.test-account.workers.dev'));
  assert.ok(!allowedHost('emreozbey.dev'));
  assert.ok(!allowedHost('evil.workers.dev'));
  assert.ok(!allowedHost('seriesmate-mcp.attacker.example'));
});

test('bad origins and oversized requests are rejected', async () => {
  for (const origin of ['https://evil.example', 'null', 'file:///etc/passwd']) {
    const response = await worker.fetch(new Request(endpoint, { headers: { Origin: origin } }), {}, context);
    assert.equal(response.status, 403);
  }
  const response = await worker.fetch(new Request(endpoint, {
    method: 'POST', body: 'x'.repeat(65_537),
  }), {}, context);
  assert.equal(response.status, 413);
});

test('same-isolate demo throttle expires after a minute', () => {
  let time = 0;
  const allowed = createLimiter(2, () => time);
  assert.equal(allowed(), true);
  assert.equal(allowed(), true);
  assert.equal(allowed(), false);
  time = 60_001;
  assert.equal(allowed(), true);
});
