import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createGlobalLimiter } from '../src/quota.mjs';
test('missing, failed or malformed quota never grants a backend call', async () => {
  for (const env of [{}, ...[() => { throw Error('offline'); },
    () => new Response('', {status: 503}), () => Response.json({}),
    () => Response.json({allowed: 'true'})].map(fetch => ({CATALOGUE_QUOTA: {
      idFromName: name => name, get: () => ({fetch}),
    }}))]) await assert.rejects(createGlobalLimiter(env)());
});
test('all callers select a fixed internal quota identity', async () => {
  const names=[];
  const env={CATALOGUE_QUOTA:{idFromName:name=>{names.push(name);return name;},get:()=>({fetch:async(url,init)=>{
    assert.equal(url,'https://quota.internal/consume'); assert.equal(init.method,'POST');
    return Response.json({allowed:false});
  }})}};
  assert.equal(await createGlobalLimiter(env)(),false);
  assert.equal(await createGlobalLimiter(env)(),false);
  assert.deepEqual(names,['seriesmate-catalogue-global-v1','seriesmate-catalogue-global-v1']);
});

test('persistent rolling window expires at 60 seconds and is bounded to 30 timestamps', async t => {
  const { CatalogueQuota } = await import('../src/catalogue-quota.mjs');
  let now = 100_000;
  t.mock.method(Date, 'now', () => now);
  let saved;
  const storage = { transactionSync: callback => callback(), sql: { exec: (query, value) => {
    if (query.startsWith('SELECT')) return saved ? [{timestamps:saved}] : [];
    if (query.startsWith('INSERT')) saved=value;
    return [];
  }}};
  const request = () => new Request('https://quota.internal/consume', {method:'POST'});
  let quota=new CatalogueQuota({storage});
  for (let i=0;i<30;i++) assert.equal((await (await quota.fetch(request())).json()).allowed,true);
  quota=new CatalogueQuota({storage});
  assert.equal((await (await quota.fetch(request())).json()).allowed,false);
  now+=59_999;
  assert.equal((await (await quota.fetch(request())).json()).allowed,false);
  now++;
  assert.equal((await (await quota.fetch(request())).json()).allowed,true);
  assert.equal(JSON.parse(saved).length,1);
  assert.equal((await quota.fetch(new Request('https://quota.internal/consume'))).status,404);
});

test('MCP awaits quota and does not call provider when denied or unavailable', async () => {
  const {createServer}=await import('../src/worker.mjs');
  const {createMcpHandler}=await import('agents/mcp/server');
  let calls=0;
  const provider={source:'seriesmate',invoke:async()=>{calls++;throw Error('must not call backend');}};
  for (const limiter of [async()=>false,async()=>{throw Error('unavailable');}]) {
    const handle=createMcpHandler(()=>createServer(limiter,provider),{allowedHostnames:['mcp.seriesmate.com']});
    const response=await handle(new Request('https://mcp.seriesmate.com/mcp',{
      method:'POST',headers:{Host:'mcp.seriesmate.com','Content-Type':'application/json',Accept:'application/json, text/event-stream'},
      body:JSON.stringify({jsonrpc:'2.0',id:1,method:'tools/call',params:{name:'search_titles',arguments:{limit:3}}}),
    }),{}, {waitUntil(){}});
    const text=await response.text();
    assert.match(text,/rate_limited|upstream_error/);
    assert.equal(calls,0);
  }
});
