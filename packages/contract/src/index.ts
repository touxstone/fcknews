import { createHash } from 'node:crypto';
import { z } from 'zod';

export const CONTRACT_VERSION = '0.1' as const;
export const MAX_SERIES_PER_QUERY = 50;

export const ErrorCode = z.enum([
  'INVALID_QUERY',
  'NOT_FOUND',
  'UNSUPPORTED_CAPABILITY',
  'RESULT_TOO_LARGE',
  'SOURCE_UNAVAILABLE',
  'SOURCE_TIMEOUT',
  'SOURCE_RATE_LIMITED',
  'SOURCE_SCHEMA_CHANGED',
  'PARTIAL_SOURCE_FAILURE',
  'AI_BUDGET_EXCEEDED',
  'AI_INVALID_OUTPUT',
  'STALE_DATA_BLOCKED',
  'INTERNAL',
]);
export type ErrorCode = z.infer<typeof ErrorCode>;

const isoDate = z.string().regex(/^\d{4}-\d{2}-\d{2}$/, 'Formato YYYY-MM-DD');

export const QuerySpec = z
  .object({
    contract: z.literal(CONTRACT_VERSION),
    sourceId: z.string().min(1),
    tableId: z.string().min(1),
    series: z
      .array(z.string().min(1))
      .min(1)
      .max(MAX_SERIES_PER_QUERY)
      .refine((series) => new Set(series).size === series.length, 'Series duplicadas'),
    from: isoDate.optional(),
    to: isoDate.optional(),
    format: z.literal('long'),
    includeSuppressed: z.literal(false),
  })
  .strict()
  .refine((spec) => !spec.from || !spec.to || spec.from <= spec.to, {
    message: "'from' no puede ser posterior a 'to'",
    path: ['from'],
  });
export type QuerySpec = z.infer<typeof QuerySpec>;

export const Attribution = z
  .object({
    licenseId: z.string().min(1),
    licenseName: z.string().min(1),
    licenseUrl: z.string().url(),
    text: z.string().min(1),
    required: z.boolean(),
  })
  .strict();
export type Attribution = z.infer<typeof Attribution>;

export const WarningCode = z.enum([
  'UNIT_UNKNOWN',
  'DIMENSION_UNRESOLVED',
  'COMPARABILITY_BREAK',
  'STALE_DATA',
  'PARTIAL_COVERAGE',
  'SOURCE_LIMITATION',
  'SERIES_UNAVAILABLE',
  'NOT_PUBLISHABLE',
]);
export type WarningCode = z.infer<typeof WarningCode>;

export const Warning = z
  .object({
    code: WarningCode,
    message: z.string().min(1),
    severity: z.enum(['info', 'warning', 'blocking']),
    scope: z
      .object({ seriesId: z.string().optional(), period: z.string().optional() })
      .strict()
      .optional(),
  })
  .strict();
export type Warning = z.infer<typeof Warning>;

export const Observation = z
  .object({
    period: z
      .object({
        year: z.number().int(),
        code: z.string().min(1),
        label: z.string().min(1),
        start: isoDate,
      })
      .strict(),
    value: z.number().nullable(),
    status: z.enum(['observed', 'suppressed', 'missing', 'notApplicable']),
  })
  .strict();
export type Observation = z.infer<typeof Observation>;

export const UnitRef = z
  .object({ code: z.string().min(1), label: z.string(), symbol: z.string().nullable().optional() })
  .strict();
export type UnitRef = z.infer<typeof UnitRef>;

export const DimensionRef = z
  .object({
    variableId: z.string().min(1),
    variable: z.string().min(1),
    valueId: z.string().min(1),
    value: z.string().min(1),
  })
  .strict();
export type DimensionRef = z.infer<typeof DimensionRef>;

export const SeriesResult = z
  .object({
    seriesId: z.string().min(1),
    label: z.string(),
    unit: UnitRef.nullable(),
    scale: z.number(),
    decimals: z.number().int().nullable(),
    dimensions: z.array(DimensionRef),
    observations: z.array(Observation),
  })
  .strict();
export type SeriesResult = z.infer<typeof SeriesResult>;

export const Provenance = z
  .object({
    sourceId: z.string().min(1),
    tableId: z.string().min(1),
    seriesIds: z.array(z.string().min(1)).min(1),
    sourceUrl: z.string().url(),
    retrievedAt: z.string().min(1),
    sourceModifiedAt: z.string().optional(),
    datasetVersion: z.string().optional(),
    adapterVersion: z.string().min(1),
  })
  .strict();
export type Provenance = z.infer<typeof Provenance>;

export const Citation = z
  .object({
    plain: z.string().min(1),
    url: z.string().url(),
    sourceUrl: z.string().url(),
    accessedAt: z.string().min(1),
  })
  .strict();
export type Citation = z.infer<typeof Citation>;

export const ResultSet = z
  .object({
    contract: z.literal(CONTRACT_VERSION),
    queryHash: z.string().length(64),
    status: z.enum(['complete', 'partial', 'truncated', 'empty']),
    source: z.object({ id: z.string(), name: z.string(), url: z.string().url() }).strict(),
    table: z.object({ id: z.string(), title: z.string(), operationId: z.string() }).strict(),
    series: z.array(SeriesResult),
    warnings: z.array(Warning),
    provenance: Provenance,
    citation: Citation,
    attribution: Attribution,
    cache: z.object({ hit: z.boolean(), ageSeconds: z.number(), ttlSeconds: z.number() }).strict(),
    limits: z
      .object({ rowsReturned: z.number().int(), rowsAvailable: z.number().int().optional(), truncated: z.boolean() })
      .strict(),
  })
  .strict();
export type ResultSet = z.infer<typeof ResultSet>;

export const ApiProblem = z
  .object({
    type: z.string(),
    title: z.string(),
    status: z.number().int(),
    code: ErrorCode,
    detail: z.string(),
    requestId: z.string().optional(),
    retryable: z.boolean(),
    fieldErrors: z
      .array(z.object({ field: z.string(), code: z.string(), message: z.string() }))
      .optional(),
    retryAfterSeconds: z.number().int().optional(),
  })
  .strict();
export type ApiProblem = z.infer<typeof ApiProblem>;

/** JSON canónico: claves ordenadas y sin espacios. */
export function canonicalJson(value: unknown): string {
  return JSON.stringify(sortKeys(value));
}

function sortKeys(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(sortKeys);
  if (value && typeof value === 'object') {
    return Object.fromEntries(
      Object.entries(value as Record<string, unknown>)
        .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
        .map(([key, item]) => [key, sortKeys(item)]),
    );
  }
  return value;
}

/** Hash estable: el orden de las series no altera la identidad de la consulta. */
export function queryHash(spec: QuerySpec): string {
  const canonical = { ...spec, series: [...spec.series].sort() };
  return createHash('sha256').update(canonicalJson(canonical), 'utf8').digest('hex');
}
