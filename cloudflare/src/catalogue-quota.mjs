// SQLite-backed Durable Object. No public route, user identifiers or catalogue data.
export class CatalogueQuota {
  constructor(ctx) {
    this.storage = ctx.storage;
    this.sql = ctx.storage.sql;
    this.sql.exec('CREATE TABLE IF NOT EXISTS quota (id INTEGER PRIMARY KEY CHECK(id = 1), timestamps TEXT NOT NULL)');
  }
  async fetch(request) {
    if (request.method !== 'POST' || new URL(request.url).pathname !== '/consume') {
      return new Response(null, { status: 404 });
    }
    const allowed = this.storage.transactionSync(() => {
      const now = Date.now();
      const rows = [...this.sql.exec('SELECT timestamps FROM quota WHERE id = 1')];
      const previous = rows.length ? JSON.parse(rows[0].timestamps) : [];
      const timestamps = previous.filter(time => time > now - 60_000);
      if (timestamps.length >= 30) return false;
      timestamps.push(now);
      this.sql.exec('INSERT INTO quota (id, timestamps) VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET timestamps = excluded.timestamps', JSON.stringify(timestamps));
      return true;
    });
    return Response.json({ allowed });
  }
}
