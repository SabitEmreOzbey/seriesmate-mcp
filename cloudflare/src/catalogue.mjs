import data from './catalogue.json' with { type: 'json' };
import { z } from 'zod';

export const catalogue = Object.freeze(data.map(value => Object.freeze(value)));
const moodTags = {
  hafif: ['light', 'comedy'], gerilimli: ['tense', 'thriller', 'crime', 'mystery'],
  huzunlu: ['melancholy', 'drama'], umutlu: ['hopeful'],
  akil_oyunu: ['puzzle', 'mystery', 'science-fiction'], rahatlatici: ['comfort'], aile: ['family'],
};
const mood = z.enum([...Object.keys(moodTags), 'kisa']);
const id = z.string().min(1).max(100).describe('Opaque catalogue ID, such as seed:003');
const optional = schema => schema.nullish();
export const schemas = {
  search_titles: z.object({
    query: z.string().max(200).default('').describe('Title text; empty for discovery'),
    kind: optional(z.enum(['series', 'movie'])).describe('Film or series filter'),
    genres: z.array(z.string().min(1).max(40)).max(8).default([])
      .describe('All required genres, lowercase English'),
    mood: optional(mood).describe('Deterministic mood filter'),
    year_min: optional(z.number().int().min(1888).max(2100)).describe('Earliest release year'),
    year_max: optional(z.number().int().min(1888).max(2100)).describe('Latest release year'),
    max_runtime: optional(z.number().int().min(1).max(1000))
      .describe('Maximum film or episode runtime in minutes'),
    limit: z.number().int().min(1).max(25).default(10).describe('Maximum result count'),
  }).strict(),
  get_title: z.object({ title_id: id }).strict(),
  get_similar_titles: z.object({
    title_id: id, limit: z.number().int().min(1).max(10).default(5).describe('Maximum similar titles'),
  }).strict(),
};
export const descriptions = {
  search_titles: 'Discover verified seed catalogue titles by text, mood, genre, year and runtime. '
    + 'Anonymous demo has illustrative metadata and no viewing history.',
  get_title: 'Verify a seed catalogue ID and get bounded details. Verify every title before recommending it.',
  get_similar_titles: 'Find similar seed titles ranked by deterministic genre/tag/year overlap, with reasons.',
};
const fields = ['id', 'name', 'kind', 'year', 'runtime', 'genres', 'summary'];
const card = title => Object.fromEntries(fields.map(field => [field, title[field]]));
export const failure = (error_code, message, retryable = false) => ({
  ok: false, error_code, message, retryable,
});

function matches(title, filters) {
  if (!title.name.toLocaleLowerCase('en').includes(filters.query.trim().toLocaleLowerCase('en'))) return false;
  if (filters.kind && title.kind !== filters.kind) return false;
  if (!filters.genres.every(genre => title.genres.includes(genre.toLowerCase()))) return false;
  if (filters.year_min != null && title.year < filters.year_min) return false;
  if (filters.year_max != null && title.year > filters.year_max) return false;
  if (filters.max_runtime != null && (title.runtime == null || title.runtime > filters.max_runtime)) return false;
  if (filters.mood === 'kisa') {
    if (title.runtime == null || title.runtime > (title.kind === 'series' ? 30 : 100)) return false;
  } else if (filters.mood) {
    if (!moodTags[filters.mood].some(tag => title.tags.includes(tag) || title.genres.includes(tag))) return false;
  }
  return true;
}

export function invoke(name, args) {
  if (!Object.hasOwn(schemas, name)) return failure('not_found', 'Unknown tool');
  const parsed = schemas[name].safeParse(args);
  if (!parsed.success) return failure('invalid_input', 'Arguments violate tool schema');
  const value = parsed.data;
  if (name === 'search_titles') {
    if (value.year_min != null && value.year_max != null && value.year_min > value.year_max) {
      return failure('invalid_input', 'year_min must not exceed year_max');
    }
    const items = catalogue.filter(title => matches(title, value)).map(card);
    return { ok: true, retryable: false, items: items.slice(0, value.limit), total: items.length };
  }
  const target = catalogue.find(title => title.id === value.title_id);
  if (!target) return failure('not_found', 'Title was not found in this catalogue');
  if (name === 'get_title') return { ok: true, retryable: false, title: target };
  const ranked = [];
  for (const title of catalogue) {
    if (title.id === target.id) continue;
    const genres = title.genres.filter(genre => target.genres.includes(genre)).sort();
    const tags = title.tags.filter(tag => target.tags.includes(tag)).sort();
    if (!genres.length && !tags.length) continue;
    let score = 3 * genres.length + 2 * tags.length;
    const reasons = [...genres.map(genre => `genre:${genre}`), ...tags.map(tag => `tag:${tag}`)];
    if (Math.abs(title.year - target.year) <= 5) {
      score += 1;
      reasons.push('released_within_5_years');
    }
    ranked.push({ title: card(title), score, reasons });
  }
  ranked.sort((a, b) => b.score - a.score || a.title.id.localeCompare(b.title.id));
  return { ok: true, retryable: false, items: ranked.slice(0, value.limit), total: ranked.length };
}
