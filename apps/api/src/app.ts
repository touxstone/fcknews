import { fileURLToPath } from 'node:url';
import cors from '@fastify/cors';
import { CONTRACT_VERSION, type ResultSet } from '@fcknews/contract';
import { FixtureClient, HttpIneClient, IneAdapter, IneError } from '@fcknews/ine';
import Fastify, { type FastifyInstance } from 'fastify';
import { ZodError } from 'zod';

export interface QueryAdapter {
  query(input: unknown): Promise<ResultSet>;
}

export interface BuildOptions {
  logger?: boolean;
  now?: () => Date;
  adapter?: QueryAdapter;
}

function createAdapter(): QueryAdapter {
  if ((process.env.INE_MODE ?? 'fixture') === 'live') {
    return new IneAdapter({
      client: new HttpIneClient(),
      clock: () => new Date().toISOString(),
    });
  }
  const manifest =
    process.env.INE_FIXTURES ??
    fileURLToPath(new URL('../../../pr0/fixtures/manifest.json', import.meta.url));
  const client = new FixtureClient(manifest);
  return new IneAdapter({ client, clock: () => client.recordedAt });
}

const SOURCE = {
  id: 'ine',
  name: 'Instituto Nacional de Estadística',
  homepage: 'https://www.ine.es/',
  license: {
    id: 'cc-by-4.0',
    name: 'Creative Commons Attribution 4.0 International',
    url: 'https://creativecommons.org/licenses/by/4.0/',
    attributionRequired: true,
    redistributionAllowed: true,
    checkedAt: '2026-12-10',
  },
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
  adapterVersion: '0.1.0',
  health: 'ok',
} as const;

function problem(status: number, code: string, detail: string, extra: Record<string, unknown> = {}) {
  return {
    type: `https://example.invalid/problems/${code.toLowerCase()}`,
    title: code.replaceAll('_', ' '),
    status,
    code,
    detail,
    retryable: false,
    ...extra,
  };
}

export function buildApp(options: BuildOptions = {}): FastifyInstance {
  const app = Fastify({ logger: options.logger ?? false });
  const now = options.now ?? (() => new Date());
  let adapter = options.adapter;
  const getAdapter = (): QueryAdapter => (adapter ??= createAdapter());

  app.register(cors, { origin: true });

  app.get('/v0/health', async () => ({
    status: 'ok',
    contract: CONTRACT_VERSION,
    adapterVersion: SOURCE.adapterVersion,
    time: now().toISOString(),
    region: process.env.FLY_REGION ?? null,
    source: { id: SOURCE.id, health: SOURCE.health },
  }));

  app.get('/v0/sources', async () => ({
    contract: CONTRACT_VERSION,
    sources: [SOURCE],
  }));

  app.post('/v0/query', async (request) => getAdapter().query(request.body));

  app.setNotFoundHandler((request, reply) => {
    reply
      .status(404)
      .header('content-type', 'application/problem+json')
      .send(problem(404, 'NOT_FOUND', `Ruta no encontrada: ${request.method} ${request.url}`));
  });

  app.setErrorHandler((error, request, reply) => {
    if (error instanceof IneError) {
      reply
        .status(error.status)
        .header('content-type', 'application/problem+json')
        .send(problem(error.status, error.code, error.message));
      return;
    }
    if (error instanceof ZodError) {
      reply
        .status(400)
        .header('content-type', 'application/problem+json')
        .send(
          problem(400, 'INVALID_QUERY', 'Parámetros inválidos', {
            fieldErrors: error.issues.map((issue) => ({
              field: issue.path.join('.'),
              code: issue.code,
              message: issue.message,
            })),
          }),
        );
      return;
    }
    request.log.error(error);
    reply
      .status(500)
      .header('content-type', 'application/problem+json')
      .send(problem(500, 'INTERNAL', 'Error interno'));
  });

  return app;
}
