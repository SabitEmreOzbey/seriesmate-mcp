// One fixed object identity for every public hostname and Worker isolate.
const quotaName = 'seriesmate-catalogue-global-v1';
export function createGlobalLimiter(env) {
  return async () => {
    if (!env.CATALOGUE_QUOTA) throw new Error('Quota binding unavailable');
    const stub = env.CATALOGUE_QUOTA.get(env.CATALOGUE_QUOTA.idFromName(quotaName));
    const response = await stub.fetch('https://quota.internal/consume', {
      method: 'POST', signal: AbortSignal.timeout(2000),
    });
    if (!response.ok) throw new Error('Quota unavailable');
    const result = await response.json();
    if (typeof result.allowed !== 'boolean') throw new Error('Invalid quota response');
    return result.allowed;
  };
}
