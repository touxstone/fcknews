import { readFileSync } from 'node:fs';
import { FixtureClient, IneAdapter } from '@fcknews/ine';
import { describe, expect, it } from 'vitest';
import { buildApp } from '../src/app.js';

const manifest = new URL('../../../pr0/fixtures/manifest.json', import.meta.url).pathname;
const client = new FixtureClient(manifest);
const adapter = new IneAdapter({ client, clock: () => client.recordedAt });
const app = buildApp({ adapter, now: () => new Date('2026-12-13T10:00:00Z') });

const f1 = {
  contract: '0.1',
  sourceId: 'ine',
  tableId: '24077',
  series: ['IPC290751'],
  format: 'long',
  includeSuppressed: false,
};

const golden = JSON.parse(
  readFileSync(new URL('../../../pr0/fixtures/golden/f1_24077_nacional.json', import.meta.url), 'utf8'),
);

describe('POST /v0/query', () => {
  it('devuelve el ResultSet del contrato', async () => {
    const response = await app.inject({ method: 'POST', url: '/v0/query', payload: f1 });
    expect(response.statusCode).toBe(200);
    expect(response.json()).toEqual(golden);
  });

  it('rechaza parámetros inválidos con problem+json', async () => {
    const response = await app.inject({
      method: 'POST',
      url: '/v0/query',
      payload: { ...f1, series: [] },
    });
    expect(response.statusCode).toBe(400);
    expect(response.headers['content-type']).toContain('application/problem+json');
    expect(response.json().code).toBe('INVALID_QUERY');
  });

  it('devuelve 404 si la tabla no existe', async () => {
    const response = await app.inject({
      method: 'POST',
      url: '/v0/query',
      payload: { ...f1, tableId: '999' },
    });
    expect(response.statusCode).toBe(404);
    expect(response.json().code).toBe('NOT_FOUND');
  });
});
