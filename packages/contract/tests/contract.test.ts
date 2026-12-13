import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { Attribution, QuerySpec, ResultSet, queryHash } from '../src/index.js';

const golden = JSON.parse(
  readFileSync(new URL('../../../pr0/fixtures/golden/f1_24077_nacional.json', import.meta.url), 'utf8'),
);

const spec = {
  contract: '0.1',
  sourceId: 'ine',
  tableId: '24077',
  series: ['IPC290751'],
  format: 'long',
  includeSuppressed: false,
} as const;

describe('QuerySpec', () => {
  it('acepta una consulta válida', () => {
    expect(QuerySpec.parse(spec).tableId).toBe('24077');
  });

  it('rechaza versión distinta', () => {
    expect(() => QuerySpec.parse({ ...spec, contract: '9.9' })).toThrow();
  });

  it('rechaza más de 50 series', () => {
    const series = Array.from({ length: 51 }, (_, i) => `S${i}`);
    expect(() => QuerySpec.parse({ ...spec, series })).toThrow();
  });

  it('rechaza series duplicadas', () => {
    expect(() => QuerySpec.parse({ ...spec, series: ['A', 'A'] })).toThrow();
  });

  it('rechaza fechas invertidas', () => {
    expect(() =>
      QuerySpec.parse({ ...spec, from: '2026-02-01', to: '2026-01-01' }),
    ).toThrow();
  });

  it('rechaza includeSuppressed true', () => {
    expect(() => QuerySpec.parse({ ...spec, includeSuppressed: true })).toThrow();
  });
});

describe('queryHash', () => {
  it('no depende del orden de las series', () => {
    const a = queryHash(QuerySpec.parse({ ...spec, series: ['A', 'B'] }));
    const b = queryHash(QuerySpec.parse({ ...spec, series: ['B', 'A'] }));
    expect(a).toBe(b);
  });

  it('cambia con los parámetros', () => {
    const base = queryHash(QuerySpec.parse(spec));
    const withFrom = queryHash(QuerySpec.parse({ ...spec, from: '2025-01-01' }));
    expect(base).not.toBe(withFrom);
  });
});

describe('ResultSet', () => {
  it('valida el golden de PR 0', () => {
    expect(() => ResultSet.parse(golden)).not.toThrow();
  });

  it('exige atribución con texto', () => {
    const attribution = { ...golden.attribution };
    delete attribution.text;
    expect(() => Attribution.parse(attribution)).toThrow();
  });
});
