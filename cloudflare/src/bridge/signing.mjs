const encoder = new TextEncoder();
export const MAX_CLOCK_SKEW_SECONDS = 60;
export const signingHeaders = {
  timestamp: 'x-seriesmate-mcp-timestamp',
  nonce: 'x-seriesmate-mcp-nonce',
  signature: 'x-seriesmate-mcp-signature',
};
const hex = (bytes) => [...bytes].map((byte) => byte.toString(16).padStart(2, '0')).join('');
function unhex(value) {
  return Uint8Array.from(value.match(/../g), (pair) => parseInt(pair, 16));
}
export function validSecret(secret) {
  return typeof secret === 'string' && /^[a-f0-9]{64}$/.test(secret);
}
function message(timestamp, nonce, body) {
  return encoder.encode(
    `seriesmate-mcp-catalog:v1\nPOST\n/mcp-catalog\n${timestamp}\n${nonce}\n${body}`,
  );
}
function key(secret, usage) {
  if (!validSecret(secret)) throw new Error('Invalid signing configuration');
  return crypto.subtle.importKey(
    'raw',
    unhex(secret),
    { name: 'HMAC', hash: 'SHA-256' },
    false,
    usage,
  );
}
export async function signRequest(secret, body, now = Date.now) {
  const timestamp = String(Math.floor(now() / 1000));
  const nonce = hex(crypto.getRandomValues(new Uint8Array(16)));
  const signature = hex(
    new Uint8Array(
      await crypto.subtle.sign(
        'HMAC',
        await key(secret, ['sign']),
        message(timestamp, nonce, body),
      ),
    ),
  );
  return {
    [signingHeaders.timestamp]: timestamp,
    [signingHeaders.nonce]: nonce,
    [signingHeaders.signature]: signature,
  };
}
export async function verifyRequest(secret, headers, body, now = Date.now) {
  const timestamp = headers.get(signingHeaders.timestamp) ?? '';
  const nonce = headers.get(signingHeaders.nonce) ?? '';
  const signature = headers.get(signingHeaders.signature) ?? '';
  if (
    !validSecret(secret) || !/^[0-9]{10,11}$/.test(timestamp) ||
    !/^[a-f0-9]{32}$/.test(nonce) || !/^[a-f0-9]{64}$/.test(signature)
  ) return false;
  if (Math.abs(Math.floor(now() / 1000) - Number(timestamp)) > MAX_CLOCK_SKEW_SECONDS) return false;
  return crypto.subtle.verify(
    'HMAC',
    await key(secret, ['verify']),
    unhex(signature),
    message(timestamp, nonce, body),
  );
}
export async function readBoundedText(body, maxBytes) {
  if (!body) return '';
  const reader = body.getReader();
  const chunks = [];
  let size = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > maxBytes) {
        await reader.cancel();
        return null;
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }
  const bytes = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return new TextDecoder('utf-8', { fatal: true }).decode(bytes);
}
