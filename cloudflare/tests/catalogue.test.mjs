import { test } from 'node:test';
import assert from 'node:assert/strict';
import { catalogue, invoke } from '../src/catalogue.mjs';

// These examples verify observable filter and ranking constraints, not implementation details.
test('public fixture has 40 titles and no user or collection data', () => {
  assert.equal(catalogue.length, 40);
  assert.equal(new Set(catalogue.map(t => t.id)).size, 40);
  for (const title of catalogue) {
    assert.equal(title.source, 'seed');
    assert.ok(title.summary.length <= 400);
    assert.ok(!('user_id' in title));
    assert.ok(!('email' in title));
  }
});

test('three short thrillers are discoverable and independently verifiable', () => {
  const response = invoke('search_titles', { mood: 'gerilimli', kind: 'series', max_runtime: 30, limit: 3 });
  assert.equal(response.ok, true);
  assert.equal(response.items.length, 3);
  for (const title of response.items) {
    assert.equal(title.kind, 'series');
    assert.ok(title.runtime <= 30);
    assert.equal(invoke('get_title', { title_id: title.id }).title.id, title.id);
  }
});

for (const mood of ['hafif', 'gerilimli', 'huzunlu', 'umutlu', 'akil_oyunu', 'rahatlatici', 'kisa', 'aile']) {
  test(`seed supports mood ${mood}`, () => {
    const response = invoke('search_titles', { mood });
    assert.ok(response.ok && response.total > 0);
  });
}
for (const input of [
  { limit: 0 }, { limit: 26 }, { limit: true }, { user_id: 'u_demo_1' },
  { year_min: 2024, year_max: 2020 }, { query: 'x'.repeat(201) },
  { mood: 'unsupported' }, { max_runtime: -1 }, { genres: [''] },
]) {
  test(`invalid search is bounded: ${JSON.stringify(input).slice(0, 80)}`, () => {
    assert.equal(invoke('search_titles', input).error_code, 'invalid_input');
  });
}

test('year and required genre filters work together', () => {
  const response = invoke('search_titles', { kind: 'movie', year_min: 2010,
    year_max: 2020, genres: ['science-fiction'], max_runtime: 100 });
  assert.ok(response.ok && response.items.length > 0);
  for (const title of response.items) {
    assert.ok(title.year >= 2010 && title.year <= 2020);
    assert.ok(title.genres.includes('science-fiction') && title.runtime <= 100);
  }
});

test('similarity is ordered and contains factual overlap reasons', () => {
  const result = invoke('get_similar_titles', { title_id: 'seed:003', limit: 10 });
  assert.ok(result.ok && result.items.length > 0 && result.items.length <= 10);
  let previous = Infinity;
  for (const item of result.items) {
    assert.notEqual(item.title.id, 'seed:003');
    assert.ok(item.reasons.length > 0);
    assert.ok(item.score <= previous);
    previous = item.score;
  }
});

test('unknown IDs and hidden personal tools cannot be used', () => {
  assert.equal(invoke('get_title', { title_id: 'missing' }).error_code, 'not_found');
  assert.equal(invoke('log_feedback', { title_id: 'seed:003', verdict: 'accepted' }).error_code, 'not_found');
  assert.equal(invoke('get_user_collection', {}).error_code, 'not_found');
});
