export async function load({ fetch }: { fetch: typeof globalThis.fetch }) {
  const base = process.env.API_URL ?? 'http://localhost:3000';
  try {
    const response = await fetch(`${base}/v0/health`, {
      signal: AbortSignal.timeout(3000),
    });
    const health = response.ok ? await response.json() : null;
    return { health, apiUrl: base };
  } catch {
    return { health: null, apiUrl: base };
  }
}
