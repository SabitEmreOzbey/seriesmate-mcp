import { parseInput, validTitleId } from './inputs.mjs';
import { signRequest, validSecret, readBoundedText } from './signing.mjs';

const fail = (error_code, message, retryable = false) => ({ ok: false, error_code, message, retryable });
const integer = (x, min, max) => Number.isInteger(x) && x >= min && x <= max;
const string = (x, max) => typeof x === 'string' && x.length <= max;
const array = (x, max, check) => Array.isArray(x) && x.length <= max && x.every(check);
const nullableInt = x => x === null || integer(x, 0, 1000000);
function titleCard(value) {
  if (!value || !validTitleId(value.id) || !string(value.name, 200) || !value.name
    || !['movie', 'series'].includes(value.kind) || !integer(value.year, 0, 9999)
    || !(value.runtime === null || integer(value.runtime, 1, 1000))
    || !array(value.genres, 24, g => string(g, 40)) || !string(value.summary, 400)) throw new Error('Invalid title');
  // Explicit projection prevents unrelated fields or raw database payloads leaving the bridge.
  return Object.fromEntries(['id', 'name', 'kind', 'year', 'runtime', 'genres', 'summary'].map(k => [k, value[k]]));
}
function resultFor(operation, args, value) {
  if (!value || typeof value.ok !== 'boolean') throw new Error('Invalid result');
  if (!value.ok) {
    const messages = { invalid_input: 'Arguments violate catalogue constraints', not_found: 'Title not found',
      forbidden: 'Catalogue operation is not allowed', unauthorized: 'Catalogue bridge authentication failed',
      timeout: 'Catalogue query timed out', rate_limited: 'Catalogue rate limit reached',
      upstream_error: 'Catalogue is temporarily unavailable' };
    if (!Object.hasOwn(messages, value.error_code)) throw new Error('Invalid error');
    return fail(value.error_code, messages[value.error_code], value.retryable === true);
  }
  if (operation === 'get_title') {
    const t = value.title;
    const card = titleCard(t);
    if (card.id !== args.title_id || t.source !== 'seriesmate'
      || !array(t.tags, 24, tag => string(tag, 40))
      || !nullableInt(t.seasons) || !nullableInt(t.episodes)) throw new Error('Invalid detail');
    return { ok: true, retryable: false, title: { ...card, tags: t.tags,
      source: 'seriesmate', seasons: t.seasons, episodes: t.episodes } };
  }
  if (!Array.isArray(value.items) || value.items.length > args.limit
    || !integer(value.total, value.items.length, 500)) throw new Error('Invalid list');
  const items = value.items.map(item => {
    if (operation === 'search_titles') return titleCard(item);
    if (!Number.isFinite(item.score) || item.score < 0
      || !array(item.reasons, 25, reason => string(reason, 120))) throw new Error('Invalid similarity');
    return { title: titleCard(item.title), score: item.score, reasons: item.reasons };
  });
  return { ok: true, retryable: false, items, total: value.total };
}

export function createSeriesmateProvider(env, fetcher = fetch) {
  const url = env.SERIESMATE_CATALOG_URL;
  const secret = env.SERIESMATE_MCP_CATALOG_SECRET;
  let configured = false;
  try {
    const parsed = new URL(url);
    configured = parsed.protocol === 'https:' && /^[a-z0-9-]+\.supabase\.co$/.test(parsed.hostname)
      && parsed.pathname === '/functions/v1/mcp-catalog' && !parsed.search && !parsed.hash
      && !parsed.username && !parsed.password && !parsed.port && validSecret(secret);
  } catch { /* A missing config is an explicit error, never seed fallback. */ }
  return {
    source: 'seriesmate', configured,
    async invoke(operation, input) {
      const args = parseInput(operation, input);
      if (!args) return fail('invalid_input', 'Arguments violate catalogue constraints');
      if (!configured) return fail('upstream_error', 'Seriesmate catalogue connection is not configured');
      let stage = 'signing';
      try {
        const body = JSON.stringify({ operation, arguments: args });
        const signedHeaders = await signRequest(secret, body);
        stage = 'connection';
        const response = await fetcher(url, { method: 'POST', redirect: 'manual',
          headers: { 'Content-Type': 'application/json', ...signedHeaders },
          body, signal: AbortSignal.timeout(5000) });
        if (!response.ok) {
          if ([401, 403].includes(response.status)) return fail('upstream_error', 'Catalogue bridge authentication failed');
          if (response.status === 429) return fail('rate_limited', 'Catalogue rate limit reached', true);
          if (response.status === 504) return fail('timeout', 'Catalogue query timed out', true);
          return fail('upstream_error', 'Catalogue bridge is temporarily unavailable', response.status >= 500);
        }
        stage = 'response_body';
        const text = await readBoundedText(response.body, 131072);
        if (text === null) throw new Error('Response too large');
        stage = 'response_json';
        const value = JSON.parse(text);
        stage = 'response_schema';
        return resultFor(operation, args, value);
      } catch (error) {
        return error?.name === 'TimeoutError' || error?.name === 'AbortError'
          ? fail('timeout', 'Catalogue request timed out', true)
          : fail('upstream_error', `Catalogue bridge failed at ${stage}`, true);
      }
    },
  };
}
