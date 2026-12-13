import cors from '@fastify/cors';
import { CONTRACT_VERSION } from '@fcknews/contract';
import Fastify, { type FastifyInstance } from 'fastify';
import { ZodError } from 'zod';

export interface BuildOptions {
  logger?: boolean;
  now?: () => Date;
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

  app.setNotFoundHandler((request, reply) => {
    reply
      .status(404)
      .header('content-type', 'application/problem+json')
      .send(problem(404, 'NOT_FOUND', `Ruta no encontrada: ${request.method} ${request.url}`));
  });

  app.setErrorHandler((error, request, reply) => {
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
