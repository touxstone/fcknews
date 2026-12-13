export interface LicenseInfo {
  id: string;
  name: string;
  url: string;
  attributionRequired: boolean;
  redistributionAllowed: boolean | 'unknown';
  checkedAt: string;
}

export interface TableDescriptor {
  sourceId: string;
  tableId: string;
  operationId: string;
  operationName: string;
  title: string;
  periodicity: 'monthly';
  coverage: { from: string; to?: string };
  seriesCount?: number;
  sourceUrl: string;
  tags: string[];
  variableNames: Record<string, string>;
  measure: 'index' | 'rate' | 'count' | 'value' | 'unknown';
  limitations: { code: string; severity: 'info' | 'warning' | 'blocking'; message: string }[];
}

export const LICENSE: LicenseInfo = {
  id: 'cc-by-4.0',
  name: 'Creative Commons Attribution 4.0 International',
  url: 'https://creativecommons.org/licenses/by/4.0/',
  attributionRequired: true,
  redistributionAllowed: true,
  checkedAt: '2026-12-10',
};

export const ATTRIBUTION_TEMPLATE =
  'Fuente: Instituto Nacional de Estadística (INE) — {operation}. ' +
  'Datos extraídos el {date} y reutilizados bajo licencia CC BY 4.0. ' +
  'El INE no avala ni es responsable del análisis derivado.';

export function attributionText(table: TableDescriptor, retrievedAt: string): string {
  const [year, month, day] = retrievedAt.slice(0, 10).split('-');
  return ATTRIBUTION_TEMPLATE.replace('{operation}', table.operationName).replace(
    '{date}',
    `${day}/${month}/${year}`,
  );
}

const IPC_COVERAGE = {
  code: 'SOURCE_LIMITATION',
  severity: 'warning' as const,
  message:
    'La tabla se anuncia desde 1961, pero la serie servida por la API comienza en 2002-01 (cambio de base). No comparar con series anteriores sin comprobar el enlace.',
};

const IPC_SOURCE_URL = (id: string) => `https://www.ine.es/jaxiT3/Datos.htm?t=${id}`;

export const TABLES: Record<string, TableDescriptor> = {
  '24077': {
    sourceId: 'ine',
    tableId: '24077',
    operationId: '25',
    operationName: 'Índice de Precios de Consumo (IPC)',
    title: 'Índice general nacional. Series desde enero de 1961',
    periodicity: 'monthly',
    coverage: { from: '2002-01-01' },
    seriesCount: 1,
    sourceUrl: IPC_SOURCE_URL('24077'),
    tags: ['ipc', 'precios', 'nacional'],
    variableNames: { '349': 'Total Nacional', '762': 'Grupo COICOP', '3': 'Tipo de dato' },
    measure: 'index',
    limitations: [IPC_COVERAGE],
  },
  '24078': {
    sourceId: 'ine',
    tableId: '24078',
    operationId: '25',
    operationName: 'Índice de Precios de Consumo (IPC)',
    title: 'Índice general por comunidades autónomas. Series desde enero de 1978',
    periodicity: 'monthly',
    coverage: { from: '2002-01-01' },
    seriesCount: 20,
    sourceUrl: IPC_SOURCE_URL('24078'),
    tags: ['ipc', 'precios', 'ccaa'],
    variableNames: {
      '70': 'Comunidades y Ciudades Autónomas',
      '349': 'Total Nacional',
      '762': 'Grupo COICOP',
      '3': 'Tipo de dato',
    },
    measure: 'index',
    limitations: [IPC_COVERAGE],
  },
  '76141': {
    sourceId: 'ine',
    tableId: '76141',
    operationId: '25',
    operationName: 'Índice de Precios de Consumo (IPC)',
    title: 'Índices provinciales: general y de grupos ECOICOP ver.2',
    periodicity: 'monthly',
    coverage: { from: '2002-01-01' },
    seriesCount: 2968,
    sourceUrl: IPC_SOURCE_URL('76141'),
    tags: ['ipc', 'precios', 'provincias'],
    variableNames: { '115': 'Provincias', '762': 'Grupo COICOP', '3': 'Tipo de dato' },
    measure: 'index',
    limitations: [
      IPC_COVERAGE,
      {
        code: 'SOURCE_LIMITATION',
        severity: 'info',
        message:
          'La tabla contiene 2.968 series; la consulta exige seleccionar series explícitamente (máximo 50 por petición).',
      },
    ],
  },
};

export const SOURCE = {
  id: 'ine',
  name: 'Instituto Nacional de Estadística',
  homepage: 'https://www.ine.es/',
  license: LICENSE,
  capabilities: {
    catalogSearch: 'curated',
    dimensionFilter: 'emulated',
    timeRange: 'emulated',
    seriesMetadata: 'native',
    periodicitySupport: ['monthly'],
    maxSeriesPerQuery: 50,
    bulkExport: true,
    rateLimit: null,
  },
  adapterVersion: '0.1.0-pr0',
  health: 'ok',
};

export function getTable(tableId: string): TableDescriptor {
  const table = TABLES[tableId];
  if (!table) throw new Error(`Tabla no registrada: ${tableId}`);
  return table;
}
