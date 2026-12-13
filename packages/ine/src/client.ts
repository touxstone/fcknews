import { readFileSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { IneError } from './errors.js';

export interface IneResponse {
  body: Buffer;
  status: number;
  url: string;
  redirects: number;
  contentType: string;
}

export interface IneClient {
  get(path: string): Promise<IneResponse>;
}

interface ManifestEntry {
  file: string;
  status: number;
  finalUrl?: string;
  request: string;
  redirects?: number;
  contentType?: string;
}

interface Manifest {
  recordedAt: string;
  baseUrl: string;
  entries: Record<string, ManifestEntry>;
}

export class FixtureClient implements IneClient {
  private readonly root: string;
  private readonly manifest: Manifest;

  constructor(manifestPath: string) {
    this.root = dirname(manifestPath);
    this.manifest = JSON.parse(readFileSync(manifestPath, 'utf8')) as Manifest;
  }

  get recordedAt(): string {
    return this.manifest.recordedAt;
  }

  async get(path: string): Promise<IneResponse> {
    const entry = this.manifest.entries[path];
    if (!entry) {
      throw new IneError('INTERNAL', 500, `Fixture no grabado para la petición: ${path}`);
    }
    const body = await readFile(resolve(this.root, entry.file));
    return {
      body,
      status: entry.status,
      url: entry.finalUrl ?? entry.request,
      redirects: entry.redirects ?? 0,
      contentType: entry.contentType ?? 'application/json',
    };
  }
}

export class HttpIneClient implements IneClient {
  constructor(
    private readonly baseUrl = 'https://servicios.ine.es/wstempus/js/ES/',
    private readonly timeoutMs = 10_000,
  ) {}

  async get(path: string): Promise<IneResponse> {
    const url = new URL(path, this.baseUrl).toString();
    let response: Response;
    try {
      response = await fetch(url, {
        headers: { Accept: 'application/json', 'User-Agent': 'fcknews/0.1' },
        signal: AbortSignal.timeout(this.timeoutMs),
      });
    } catch {
      throw new IneError('SOURCE_UNAVAILABLE', 502, `Error de red en ${url}`);
    }
    const body = Buffer.from(await response.arrayBuffer());
    if (!response.ok) {
      const code =
        response.status === 404
          ? 'NOT_FOUND'
          : response.status === 429
            ? 'SOURCE_RATE_LIMITED'
            : 'SOURCE_UNAVAILABLE';
      throw new IneError(code, response.status, `Origen respondió ${response.status} en ${url}`);
    }
    const contentType = response.headers.get('content-type') ?? '';
    if (!contentType.includes('json') && !/^[[{]/.test(body.toString('utf8', 0, 1))) {
      throw new IneError('SOURCE_SCHEMA_CHANGED', 502, `Se esperaba JSON y llegó ${contentType}`);
    }
    return { body, status: response.status, url: response.url, redirects: 0, contentType };
  }
}
