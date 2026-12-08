import { build } from 'esbuild';
import { mkdir } from 'node:fs/promises';

await mkdir('dist', { recursive: true });
await build({
  entryPoints: ['src/index.mjs'],
  outfile: 'dist/seriesmate-mcp.js',
  bundle: true,
  format: 'esm',
  platform: 'browser',
  target: 'es2022',
  minify: true,
  legalComments: 'eof',
  external: ['cloudflare:*', 'node:*'],
});
console.log('Built dist/seriesmate-mcp.js: real read-only MCP Worker, with bundled catalogue.');
