import { createHash } from 'node:crypto';
import {
  QuerySpec,
  queryHash,
  type ResultSet,
  type SeriesResult,
  type Warning,
} from '@fcknews/contract';
import { attributionText, SOURCE, TABLES, type TableDescriptor } from './catalog.js';
import type { IneClient, IneResponse } from './client.js';
import { parseScales, parseUnits, type UnitRef } from './codes.js';
import { IneError } from './errors.js';
import { normalizeSeries } from './normalize.js';

const MAX_ROWS = 50_000;
const CONCURRENCY = 4;

interface SeriesMeta {
  Decimales?: number;
}

interface FetchOk {
  id: string;
  response: IneResponse;
}
interface FetchFail {
  id: string;
  error: unknown;
}
type FetchResult = FetchOk | FetchFail;

function json(response: IneResponse): unknown {
  return JSON.parse(response.body.toString('utf8'));
}

function datasetVersion(bodies: Buffer[]): string {
  const hash = createHash('sha256');
  for (const body of bodies) {
    const length = Buffer.alloc(8);
    length.writeBigUInt64BE(BigInt(body.length));
    hash.update(length);
    hash.update(body);
  }
  return hash.digest('hex');
}

async function mapLimit<T, R>(
  items: T[],
  limit: number,
  fn: (item: T) => Promise<R>,
): Promise<R[]> {
  const out: R[] = [];
  for (let start = 0; start < items.length; start += limit) {
    const chunk = items.slice(start, start + limit);
    out.push(...(await Promise.all(chunk.map(fn))));
  }
  return out;
}

function dedupeWarnings(warnings: Warning[]): Warning[] {
  const seen = new Set<string>();
  const out: Warning[] = [];
  for (const warning of warnings) {
    const key = `${warning.code}|${warning.message}|${warning.scope?.seriesId ?? ''}`;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(warning);
  }
  return out;
}

export interface IneAdapterOptions {
  client: IneClient;
  /** ISO-8601. En modo fixtures se usa el `recordedAt` del manifiesto. */
  clock?: () => string;
  maxRows?: number;
}

export class IneAdapter {
  private readonly client: IneClient;
  private readonly clock: () => string;
  private readonly maxRows: number;
  private units?: Record<string, UnitRef>;
  private scales?: Record<string, number>;
  private readonly seriesMeta = new Map<string, Record<string, SeriesMeta>>();
  private readonly metaWarnings = new Map<string, Warning[]>();

  constructor(options: IneAdapterOptions) {
    this.client = options.client;
    this.clock = options.clock ?? (() => new Date().toISOString());
    this.maxRows = options.maxRows ?? MAX_ROWS;
  }

  async query(input: unknown): Promise<ResultSet> {
    const spec = QuerySpec.parse(input);
    const table = TABLES[spec.tableId];
    if (!table) throw new IneError('NOT_FOUND', 404, `Tabla no registrada: ${spec.tableId}`);
    const retrievedAt = this.clock();

    const [units, scales] = await Promise.all([this.loadUnits(), this.loadScales()]);
    const [seriesMeta, metaWarnings] = await this.loadSeriesMeta(table);

    const fetched = await mapLimit(spec.series, CONCURRENCY, async (id) => {
      try {
        const response = await this.client.get(`DATOS_SERIE/${id}?nult=100000&tip=M`);
        return { id, response } as FetchResult;
      } catch (error) {
        return { id, error } as FetchResult;
      }
    });

    const warnings: Warning[] = [...metaWarnings, ...(table.limitations as Warning[])];
    const seriesResults: SeriesResult[] = [];
    const bodies: Buffer[] = [];
    const failures: FetchFail[] = [];

    for (const item of fetched) {
      if ('error' in item) {
        failures.push(item);
        continue;
      }
      const raw = json(item.response) as Record<string, unknown>;
      const normalized = normalizeSeries(raw, table, units, scales, seriesMeta[item.id] as Record<string, unknown> | undefined);
      seriesResults.push(normalized.series);
      warnings.push(...normalized.warnings);
      bodies.push(item.response.body);
    }

    if (seriesResults.length === 0) {
      const first = failures[0];
      if (first) throw first.error;
      throw new IneError('SOURCE_UNAVAILABLE', 502, 'Sin datos de origen');
    }

    for (const failure of failures) {
      const detail = failure.error instanceof Error ? failure.error.message : String(failure.error);
      warnings.push({
        code: 'SERIES_UNAVAILABLE',
        severity: 'warning',
        message: `No se pudo obtener la serie ${failure.id}: ${detail}`,
        scope: { seriesId: failure.id },
      });
    }

    const filtered = filterByDates(seriesResults, spec.from, spec.to);
    const rows = filtered.reduce((sum, series) => sum + series.observations.length, 0);
    if (rows > this.maxRows) {
      throw new IneError(
        'RESULT_TOO_LARGE',
        413,
        `${rows} filas superan el máximo de ${this.maxRows}; acota el rango o las series`,
      );
    }

    const status = failures.length > 0 ? 'partial' : rows === 0 ? 'empty' : 'complete';
    const date = retrievedAt.slice(0, 10);

    return {
      contract: '0.1',
      queryHash: queryHash(spec),
      status,
      source: { id: SOURCE.id, name: SOURCE.name, url: SOURCE.homepage },
      table: { id: table.tableId, title: table.title, operationId: table.operationId },
      series: filtered,
      warnings: dedupeWarnings(warnings),
      provenance: {
        sourceId: SOURCE.id,
        tableId: spec.tableId,
        seriesIds: [...spec.series],
        sourceUrl: table.sourceUrl,
        retrievedAt,
        adapterVersion: SOURCE.adapterVersion,
        datasetVersion: datasetVersion(bodies),
      },
      citation: {
        plain: `${SOURCE.name}. ${table.title}. Tabla ${table.tableId}. Consultado el ${date}.`,
        url: table.sourceUrl,
        sourceUrl: table.sourceUrl,
        accessedAt: retrievedAt,
      },
      attribution: {
        licenseId: SOURCE.license.id,
        licenseName: SOURCE.license.name,
        licenseUrl: SOURCE.license.url,
        text: attributionText(table, retrievedAt),
        required: SOURCE.license.attributionRequired,
      },
      cache: { hit: false, ageSeconds: 0, ttlSeconds: 86_400 },
      limits: { rowsReturned: rows, rowsAvailable: rows, truncated: false },
    };
  }

  private async loadUnits(): Promise<Record<string, UnitRef>> {
    if (!this.units) {
      try {
        this.units = parseUnits(json(await this.client.get('UNIDADES')));
      } catch (error) {
        throw new IneError('SOURCE_UNAVAILABLE', 502, `No se pudieron cargar unidades: ${String(error)}`);
      }
    }
    return this.units;
  }

  private async loadScales(): Promise<Record<string, number>> {
    if (!this.scales) {
      try {
        this.scales = parseScales(json(await this.client.get('ESCALAS')));
      } catch (error) {
        throw new IneError('SOURCE_UNAVAILABLE', 502, `No se pudieron cargar escalas: ${String(error)}`);
      }
    }
    return this.scales;
  }

  private async loadSeriesMeta(
    table: TableDescriptor,
  ): Promise<[Record<string, SeriesMeta>, Warning[]]> {
    const cached = this.seriesMeta.get(table.tableId);
    if (cached) return [cached, this.metaWarnings.get(table.tableId) ?? []];
    try {
      const payload = json(await this.client.get(`SERIES_TABLA/${table.tableId}`));
      if (!Array.isArray(payload)) throw new Error('SERIES_TABLA no es una lista');
      const map: Record<string, SeriesMeta> = {};
      for (const item of payload as Record<string, unknown>[]) {
        if (item.COD) map[String(item.COD)] = item as SeriesMeta;
      }
      this.seriesMeta.set(table.tableId, map);
      this.metaWarnings.set(table.tableId, []);
      return [map, []];
    } catch (error) {
      if (error instanceof IneError && error.code === 'INTERNAL') throw error;
      const warning: Warning = {
        code: 'SOURCE_LIMITATION',
        severity: 'info',
        message:
          'Metadatos de serie no disponibles; decimales y atributos opcionales quedan sin declarar.',
      };
      this.seriesMeta.set(table.tableId, {});
      this.metaWarnings.set(table.tableId, [warning]);
      return [{}, [warning]];
    }
  }
}

function filterByDates(
  series: SeriesResult[],
  from?: string,
  to?: string,
): SeriesResult[] {
  return series
    .map((item) => ({
      ...item,
      observations: item.observations.filter((obs) => {
        if (from && obs.period.start < from) return false;
        if (to && obs.period.start > to) return false;
        return true;
      }),
    }))
    .filter((item) => item.observations.length > 0);
}
