import { operations, parseInput } from './inputs.mjs';
import { readBoundedText, validSecret, verifyRequest } from './signing.mjs';
const reply = (status, error_code, message, retryable = false) =>
  Response.json({
    ok: false,
    error_code,
    message,
    retryable,
  }, { status, headers: { 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' } });
export function createHandler({ secret, execute, now = Date.now }) {
  // Replay protection is best effort per isolate; timestamps bound the cross-isolate window.
  const seen = new Map();
  return async (request) => {
    if (!validSecret(secret)) {
      return reply(503, 'upstream_error', 'Catalogue bridge is not configured');
    }
    if (request.headers.has('origin')) {
      return reply(403, 'forbidden', 'Server-to-server requests only');
    }
    if (request.method !== 'POST') return reply(405, 'invalid_input', 'POST required');
    const contentType = request.headers.get('content-type')?.split(';')[0].trim();
    if (contentType !== 'application/json') return reply(415, 'invalid_input', 'JSON required');
    let payload;
    try {
      const body = await readBoundedText(request.body, 8192);
      if (body === null) return reply(413, 'invalid_input', 'Request body too large');
      if (!await verifyRequest(secret, request.headers, body, now)) {
        return reply(401, 'unauthorized', 'Invalid request signature');
      }
      const nonce = request.headers.get('x-seriesmate-mcp-nonce');
      for (const [key, time] of seen) if (time < now() - 120_000) seen.delete(key);
      if (seen.has(nonce)) return reply(401, 'unauthorized', 'Request already used');
      if (seen.size >= 2048) return reply(429, 'rate_limited', 'Bridge is busy', true);
      seen.set(nonce, now());
      payload = JSON.parse(body);
    } catch {
      return reply(400, 'invalid_input', 'Invalid request');
    }
    if (
      !payload || typeof payload !== 'object' || Array.isArray(payload) ||
      Object.keys(payload).some((key) => !['operation', 'arguments'].includes(key)) ||
      !operations.includes(payload.operation)
    ) return reply(400, 'invalid_input', 'Unsupported operation');
    const args = parseInput(payload.operation, payload.arguments);
    if (!args) return reply(400, 'invalid_input', 'Arguments violate tool schema');
    try {
      const result = await execute(payload.operation, args);
      return Response.json(result, {
        headers: { 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' },
      });
    } catch (error) {
      return error?.name === 'TimeoutError' || error?.name === 'AbortError'
        ? reply(504, 'timeout', 'Catalogue request timed out', true)
        : reply(502, 'upstream_error', 'Catalogue is temporarily unavailable', true);
    }
  };
}
