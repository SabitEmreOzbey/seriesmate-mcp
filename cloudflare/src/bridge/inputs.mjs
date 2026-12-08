export const operations = ['search_titles', 'get_title', 'get_similar_titles'];
const moods = [
  'hafif',
  'gerilimli',
  'huzunlu',
  'umutlu',
  'akil_oyunu',
  'rahatlatici',
  'kisa',
  'aile',
];
const record = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
const integer = (value, min, max) => Number.isInteger(value) && value >= min && value <= max;
const optional = (value, test) => value == null || test(value);
export function validTitleId(value) {
  if (typeof value !== 'string' || !/^seriesmate:[1-9][0-9]{0,18}$/.test(value)) return false;
  return BigInt(value.slice(11)) <= 9223372036854775807n;
}
export function parseInput(operation, input) {
  if (!operations.includes(operation) || !record(input)) return null;
  if (operation !== 'search_titles') {
    const allowed = operation === 'get_title' ? ['title_id'] : ['title_id', 'limit'];
    if (Object.keys(input).some((key) => !allowed.includes(key)) || !validTitleId(input.title_id)) {
      return null;
    }
    if (
      operation === 'get_similar_titles' &&
      !integer(input.limit === undefined ? 5 : input.limit, 1, 10)
    ) return null;
    return operation === 'get_title'
      ? { title_id: input.title_id }
      : { title_id: input.title_id, limit: input.limit ?? 5 };
  }
  const allowed = [
    'query',
    'kind',
    'genres',
    'mood',
    'year_min',
    'year_max',
    'max_runtime',
    'limit',
  ];
  if (Object.keys(input).some((key) => !allowed.includes(key))) return null;
  const query = input.query === undefined ? '' : input.query;
  const genres = input.genres === undefined ? [] : input.genres;
  const limit = input.limit === undefined ? 10 : input.limit;
  if (
    typeof query !== 'string' || query.length > 100 || !Array.isArray(genres) ||
    genres.length > 8 ||
    !genres.every((g) => typeof g === 'string' && g.length >= 1 && g.length <= 40) ||
    !integer(limit, 1, 25) || !optional(input.kind, (x) => ['series', 'movie'].includes(x)) ||
    !optional(input.mood, (x) => moods.includes(x)) ||
    !optional(input.year_min, (x) => integer(x, 1888, 2100)) ||
    !optional(input.year_max, (x) => integer(x, 1888, 2100)) ||
    !optional(input.max_runtime, (x) => integer(x, 1, 1000)) ||
    (input.year_min != null && input.year_max != null && input.year_min > input.year_max)
  ) return null;
  return {
    query,
    genres: genres.map((g) => g.toLowerCase()),
    limit,
    kind: input.kind ?? null,
    mood: input.mood ?? null,
    year_min: input.year_min ?? null,
    year_max: input.year_max ?? null,
    max_runtime: input.max_runtime ?? null,
  };
}
