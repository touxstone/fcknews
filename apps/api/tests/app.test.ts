import { describe, expect, it } from 'vitest';
import { buildApp } from '../src/app.js';

const app = buildApp({ now: () => new Date('2026-12-12T10:00:00Z') });

describe('API', () => {
  it('responde al estado con contrato y fuente', async () => {
    const response = await app.inject({ method: 'GET', url: '/v0/health' });
    expect(response.statusCode).toBe(200);
    const body = response.json();
    expect(body.status).toBe('ok');
    expect(body.contract).toBe('0.1');
    expect(body.source.id).toBe('ine');
    expect(body).toHaveProperty('region');
    expect(body.time).toBe('2026-12-12T10:00:00.000Z');
  });

  it('publica la fuente con licencia CC BY 4.0', async () => {
    const response = await app.inject({ method: 'GET', url: '/v0/sources' });
    expect(response.statusCode).toBe(200);
    const body = response.json();
    expect(body.sources[0].license.id).toBe('cc-by-4.0');
    expect(body.sources[0].capabilities.maxSeriesPerQuery).toBe(50);
  });

  it('devuelve problem+json en rutas desconocidas', async () => {
    const response = await app.inject({ method: 'GET', url: '/v0/nope' });
    expect(response.statusCode).toBe(404);
    expect(response.headers['content-type']).toContain('application/problem+json');
    expect(response.json().code).toBe('NOT_FOUND');
  });
});
