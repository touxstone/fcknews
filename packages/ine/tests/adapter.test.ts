import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { IneAdapter } from '../src/adapter.js';
import { FixtureClient, type IneClient, type IneResponse } from '../src/client.js';
import { IneError } from '../src/errors.js';

const manifestUrl = new URL('../../../pr0/fixtures/manifest.json', import.meta.url);
const manifest = JSON.parse(readFileSync(manifestUrl, 'utf8')) as { recordedAt: string };
const recordedAt = manifest.recordedAt;

function golden(name: string) {
  return JSON.parse(
    readFileSync(new URL(`../../../pr0/fixtures/golden/${name}.json`, import.meta.url), 'utf8'),
  );
}

function makeAdapter(client: IneClient = new FixtureClient(manifestUrl.pathname), maxRows?: number) {
  return new IneAdapter({ client, clock: () => recordedAt, maxRows });
}

const specs = {
  f1: {
    contract: '0.1',
    sourceId: 'ine',
    tableId: '24077',
    series: ['IPC290751'],
    format: 'long',
    includeSuppressed: false,
  },
  f2: {
    contract: '0.1',
    sourceId: 'ine',
    tableId: '24078',
    series: ['IPC290751', 'IPC293660', 'IPC294108', 'IPC294332'],
    format: 'long',
    includeSuppressed: false,
  },
  f3: {
    contract: '0.1',
    sourceId: 'ine',
    tableId: '76141',
    series: ['IPC305800', 'IPC305856', 'IPC307256'],
    format: 'long',
    includeSuppressed: false,
  },
} as const;

describe('IneAdapter', () => {
  it('reproduce el golden f1', async () => {
    const result = await makeAdapter().query(specs.f1);
    expect(result).toEqual(golden('f1_24077_nacional'));
  });

  it('reproduce el golden f2', async () => {
    const result = await makeAdapter().query(specs.f2);
    expect(result).toEqual(golden('f2_24078_ccaa'));
  });

  it('reproduce el golden f3', async () => {
    const result = await makeAdapter().query(specs.f3);
    expect(result).toEqual(golden('f3_76141_provincias'));
  });

  it('filtra por fechas', async () => {
    const result = await makeAdapter().query({ ...specs.f1, from: '2026-01-01' });
    expect(result.series[0]?.observations).toHaveLength(10);
    expect(result.series[0]?.observations[0]?.period.start).toBe('2026-01-01');
  });

  it('devuelve vacío, no error, si el rango no tiene datos', async () => {
    const result = await makeAdapter().query({ ...specs.f1, from: '2099-01-01' });
    expect(result.status).toBe('empty');
    expect(result.series).toEqual([]);
    expect(result.limits.rowsReturned).toBe(0);
  });

  it('rechaza tablas no registradas', async () => {
    await expect(makeAdapter().query({ ...specs.f1, tableId: '999' })).rejects.toMatchObject({
      code: 'NOT_FOUND',
    });
  });

  it('rechaza un contrato desconocido', async () => {
    await expect(makeAdapter().query({ ...specs.f1, contract: '9.9' })).rejects.toThrow();
  });

  it('marca partial si una serie falla', async () => {
    const inner = new FixtureClient(manifestUrl.pathname);
    const client: IneClient = {
      async get(path: string): Promise<IneResponse> {
        if (path.startsWith('DATOS_SERIE/IPC294332')) {
          throw new IneError('NOT_FOUND', 404, 'serie no encontrada');
        }
        return inner.get(path);
      },
    };
    const result = await makeAdapter(client).query(specs.f2);
    expect(result.status).toBe('partial');
    expect(result.series).toHaveLength(3);
    expect(result.warnings.some((w) => w.code === 'SERIES_UNAVAILABLE')).toBe(true);
  });

  it('lanza si todas las series fallan', async () => {
    const client: IneClient = {
      async get(path: string): Promise<IneResponse> {
        if (path.startsWith('DATOS_SERIE/')) throw new IneError('NOT_FOUND', 404, 'sin serie');
        return new FixtureClient(manifestUrl.pathname).get(path);
      },
    };
    await expect(makeAdapter(client).query(specs.f2)).rejects.toMatchObject({ code: 'NOT_FOUND' });
  });

  it('aplica el límite de filas', async () => {
    await expect(makeAdapter(undefined, 10).query(specs.f1)).rejects.toMatchObject({
      code: 'RESULT_TOO_LARGE',
      status: 413,
    });
  });

  it('es reproducible', async () => {
    const first = await makeAdapter().query(specs.f2);
    const second = await makeAdapter().query(specs.f2);
    expect(first).toEqual(second);
  });
});
