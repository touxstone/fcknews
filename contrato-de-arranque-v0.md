# Contrato de arranque v0

**Proyecto:** aplicación web portable para explorar y citar datos públicos (piloto INE)
**Versión:** 0.2.0 · **Fecha:** 2026-12-12 · **Estado:** vigente para PR 1; forja GitHub y stack fijados (§15)
**Sustituye:** §5 (arquitectura lógica y contrato de adaptador) y los criterios de aceptación de PR 1–PR 3 de [design-and-pr-plan.md](design-and-pr-plan.md)
**Ámbito:** piloto sobre una operación del INE, catálogo curado, sin MCP y sin IA en el camino crítico.

> Convención normativa: **DEBE** = requisito verificable; **DEBERÍA** = recomendación fuerte; **PUEDE** = opcional. Los umbrales numéricos son parte del contrato, no del anexo.

---

# Parte I — Preámbulo: diagnóstico

## 1.1 Evidencia medida sobre la fuente (2026-12-08)

Todo lo siguiente se comprobó contra la API pública `servicios.ine.es/wstempus/js/ES`, sin credenciales.

| # | Hecho | Dato | Consecuencia |
|---|---|---|---|
| E1 | Catálogo de operaciones | 166 operaciones | Punto de partida acotado |
| E2 | Cobertura real | 110 operaciones publican tablas; **56 no publican ninguna**; 7.085 tablas en total | La API no cubre el INE: la app no puede prometer cobertura universal |
| E3 | Calidad de metadatos | 30/166 operaciones sin descripción; 14 sin URL | "Desconocido" debe ser un valor de primera clase |
| E4 | CORS | Sin `Access-Control-Allow-Origin`; `Cross-Origin-Resource-Policy: same-site` | El backend no es opcional |
| E5 | Redirecciones | `DATOS_TABLA` responde **301** a `jsCache` | Cliente con seguimiento de redirecciones acotado |
| E6 | Volumen | Tabla 76141: **2.968 series**, 724 KB de metadatos; `?nult=1` → 427 KB en 3,6 s | La unidad de trabajo es la serie, no la tabla |
| E7 | Semántica inestable | `nult=1` → 0 puntos; `nult=3` → 2; `nult=12` → 11; `tip=A` → histórico completo | `nult` no es fiable: no se usa como contrato |
| E8 | Dimensiones | `VARIABLES_TABLA` da grupos; `VARIABLES/{id}` da valores; **no se localizó** endpoint serie→valores | Los filtros se emulan por selección de series |
| E9 | Códigos | Unidad, escala y periodo son claves numéricas; fechas en epoch ms; `"null"` como cadena | Normalización obligatoria y testeada |
| E10 | Periodicidad | El id de periodicidad no es estable entre tablas (1 y 12 aparecen para mensual) | Resolver por nombre + caché, nunca por id asumido |

## 1.2 Lectura: ocho reglas que el contrato debe respetar

- **R1.** El backend es obligatorio (E4). Ninguna llamada a la fuente desde el cliente.
- **R2.** La serie es la unidad atómica de consulta y de caché (E6, E7). La tabla es solo catálogo.
- **R3.** No existe filtrado nativo por dimensión: se seleccionan series (E8). Las dimensiones sí son nativas con `?tip=M` (H3), y se usan para mostrar y filtrar en la UI, no para delegar el filtro en la fuente.
- **R4.** Los metadatos son incompletos (E3, E9): ausencia declarada, nunca inferida.
- **R5.** Cada tabla tiene rarezas propias (E7). El adaptador se prueba con fixtures por tabla.
- **R6.** La cobertura es parcial (E2): el catálogo declara lo que no cubre.
- **R7.** No hay SLA, clave ni límite publicado: el presupuesto de peticiones, la caché y los reintentos son nuestros.
- **R8.** La licencia no viene en la API: es un campo curado y obligatorio.

## 1.3 Análisis de arquitectura por coste de tokens

### 1.3.1 La transacción como unidad de coste

La unidad de negocio no es la consulta HTTP ni la llamada al modelo: es la **respuesta verificada** (una cifra que un usuario puede citar con su procedencia). Su coste es:

```
C_respuesta = C_tokens + C_origen + C_cómputo + C_curación_amortizada
```

Los tres últimos son casi constantes; **C_tokens es la única partida que el diseño puede multiplicar por 100**. Por eso el diseño se elige por coste por transacción, no por elegancia.

### 1.3.2 Modelo de coste de una consulta con IA

```
T_in  = T_sistema + T_esquema + T_digesto + T_historial
C     = T_in · p_in + T_out · p_out − ahorro_caché
```

Precios de referencia (2026-12, `deepseek-flash`): `p_in = $0,30/M`, `p_out = $1,20/M`, entrada cacheada `$0,006/M`. La tabla de precios es **configuración**, no constante: el contrato fija los topes de tokens; el precio se recalcula.

### 1.3.3 Cuatro arquitecturas posibles

| | A0 Determinista | A1 Plan estructurado | A2 Agente con herramientas | A3 Contexto completo |
|---|---|---|---|---|
| El modelo ve | nada | pregunta + ≤12 candidatos | resultados de herramientas | catálogo/datos crudos |
| Tokens típicos | 0 | ~1.500 in / 250 out | ~60.000 in / 1.000 out | ~200.000 in / 1.000 out |
| $/consulta | 0 | $0,00075 | $0,019 | $0,061 |
| 10.000 consultas | 0 | $7,5 | $192 | $612 |
| Latencia | ms | 0,5–1,5 s | 5–20 s | 5–15 s + riesgo de corte |
| Riesgo de cifra inventada | nulo | bajo (solo ids) | medio | alto |
| Contexto | — | holgado | ajustado | al límite o imposible |
| Complejidad operativa | baja | baja | alta | media pero frágil |
| Fallback | — | UI guiada | ninguno limpio | ninguno |

Con `deepseek-v4-pro` ($1,32/M entrada) el escenario A3 sube a **$0,27 por consulta**: 360 veces A1.

### 1.3.4 Decisión

- **A1 es la arquitectura por defecto** cuando hace falta IA: el modelo devuelve un `QuerySpec` validado; el backend consulta y calcula.
- **A0 está siempre disponible** y es el camino principal del producto.
- **A2 se permite solo** en un modo exploratorio tras bandera, con tope de 2 llamadas y 15.000 tokens por sesión.
- **A3 queda prohibido.** Ni catálogo completo, ni tablas, ni observaciones en el contexto.

La razón no es solo económica: A2/A3 degradan la precisión justo en la garantía que vende el producto (que la cifra sea la de la fuente) y hacen imposible demostrar el criterio de aceptación del PR 7.

### 1.3.5 Invariantes derivados del coste

- **I-T1.** El modelo nunca recibe observaciones; solo identificadores y metadatos acotados.
- **I-T2.** El digesto de candidatos se construye con código determinista y tiene tope duro de 1.200 tokens (p95).
- **I-T3.** Máximo 2 llamadas al modelo por petición; sin bucles de herramientas.
- **I-T4.** Las llamadas son sin estado: no se reenvía historial (el historial es el principal coste cuadrático).
- **I-T5.** Al agotarse el presupuesto, se degrada a UI guiada; nunca se responde con menos rigor.
- **I-T6.** Toda respuesta con IA registra tokens de entrada, salida, caché y coste estimado.

### 1.3.6 Presupuesto numérico (contrato)

| Parámetro | Objetivo | Tope duro |
|---|---|---|
| `T_sistema` | 500 | 700 |
| `T_esquema` | 400 | 600 |
| `T_digesto` | 900 | 1.200 |
| `T_historial` | 0 | 0 |
| `T_in` por llamada | 1.500 | 3.000 |
| `T_out` por llamada | 200 | 300 |
| Llamadas por petición | 1 | 2 |
| Tokens por sesión | 10.000 | 20.000 |
| Tokens por IP/día | 50.000 | 100.000 |

Al superar un tope: `429 AI_BUDGET_EXCEEDED` con `fallback: "guided"`.

### 1.3.7 Sensibilidad y escala

Con un 30 % de consultas asistidas por IA (el resto, deterministas):

| Consultas/mes | A1 (techo) | A2 | A3 |
|---|---|---|---|
| 1.000 | $0,4 | $5,8 | $18 |
| 10.000 | $3,8 | $58 | $184 |
| 100.000 | $38 | $576 | $1.836 |

Ni siquiera el peor escenario arruina la beta. **El token no decide la viabilidad; decide la latencia, la precisión y el techo de escala.** Lo que sí decide la viabilidad es la curaduría: a 1.000 respuestas/mes, 5 días de curaduría amortizados a 12 meses pesan ≈ €0,17 por respuesta, frente a ≈ €0,004 de tokens. **El coste por transacción lo domina el trabajo humano, no el modelo.**

### 1.3.8 Anti-patrones que este contrato prohíbe

1. Meter la tabla o el catálogo en el prompt "porque cabe".
2. Herramientas que devuelven JSON crudo al modelo.
3. Reenviar el historial completo en cada turno.
4. Reintentos automáticos del modelo sin tope.
5. Dejar que el modelo decida en bucle qué consultar.
6. Explicaciones en prosa libre que contengan cifras.

---

# Parte II — Contrato de arranque

## 2. Alcance del arranque (v0)

| Dentro | Fuera |
|---|---|
| 1 operación (IPC), 10–30 tablas curadas | Cobertura completa del INE (110/166 operaciones) |
| Periodicidad **mensual** únicamente | Trimestral, anual, decenal (v0.1) |
| Búsqueda por nombre sobre catálogo curado | Búsqueda semántica o indexación de 7.085 tablas |
| Tabla + línea/barra + mapa coroplético + export CSV/PNG/SVG | Editor de gráficos, dashboards |
| Cita reproducible y permalink | Verificación automática de afirmaciones |
| PWA instalable | Offline de datos |
| Sin IA en el camino crítico (A0) | IA libre, MCP, multilingüe |

**Criterio de extensibilidad:** el contrato se considera validado cuando una segunda periodicidad (anual, padrón) entra sin modificar el núcleo, solo el adaptador y el catálogo.

## 3. Promesas y no-promesas

| # | Promesa | Prueba |
|---|---|---|
| P1 | Toda cifra visible se rastrea a tabla, serie, unidad y fecha de consulta | Inspección de `provenance` en el 100 % de las respuestas |
| P2 | Una consulta se reproduce con el mismo resultado | `queryHash` + `GET /v0/query/{hash}` |
| P3 | Los límites y ausencias se declaran antes que los datos | `warnings[]` visible en UI y API |
| P4 | La app funciona sin IA | Prueba con IA desactivada por bandera |
| P5 | Se instala como PWA y se usa en móvil | Checklist de instalación + prueba manual |
| P6 | Toda exportación (PNG, SVG, CSV) y, cuando exista, el embed llevan atribución y `queryHash` | Inspección de los artefactos exportados |

| # | No-promesa | Motivo |
|---|---|---|
| N1 | Cobertura universal | E2 |
| N2 | Comparabilidad automática entre series | No existe en la fuente; es curaduría |
| N3 | Funcionamiento offline | Decisión de producto del plan |
| N4 | Detección automática de afirmaciones falsas | Fuera de alcance |
| N5 | Datos en tiempo real | Periodicidad mensual |

## 4. Invariantes del sistema

- **I1.** Ninguna cifra mostrada se origina en el modelo.
- **I2.** Toda observación tiene procedencia completa o el resultado es inválido.
- **I3.** Unidad desconocida se declara (`null` + `UNIT_UNKNOWN`), nunca se asume.
- **I4.** Error ≠ vacío: todo fallo tiene código y estado HTTP.
- **I5.** El contrato está versionado; el cliente declara versión.
- **I6.** Mismo `QuerySpec` + misma `datasetVersion` ⇒ mismo `ResultSet`, salvo `retrievedAt` y campos de caché.
- **I7.** El modelo solo ve identificadores y metadatos acotados (I-T1).
- **I8.** Presupuesto de tokens aplicado en servidor; al agotarse, degradación explícita (I-T5).
- **I9.** La caché nunca se presenta como dato actual: `retrievedAt` y `sourceModifiedAt` siempre visibles.
- **I10.** Los valores suprimidos no se imputan ni se representan como cero.
- **I11.** Toda fuente declara licencia y atribución; si faltan, el resultado se marca `notPublishable`.
- **I12.** El adaptador declara capacidades honestas: `native`, `emulated` o `unsupported`.
- **I13.** El paquete no incluye SDK ni marca de proveedor de IA; el proveedor se configura por entorno y su ausencia no altera P1–P5.
- **I14.** Todo artefacto exportado (PNG, SVG, CSV y embed) conserva `attribution.text`, `queryHash` y fecha de consulta.

## 5. Modelo de dominio

| Entidad | Identidad | Notas |
|---|---|---|
| `Source` | `sourceId` (`ine`) | Licencia y capacidades |
| `Operation` | `operationId` | Agrupación editorial (IPC) |
| `Table` | `tableId` (24077) | Unidad de catálogo |
| `Variable` | `variableId` | Dimensión (territorio, grupo COICOP) |
| `Value` | `valueId` | Valor de una dimensión |
| `Series` | `seriesId` (`IPC290751`) | Unidad atómica de consulta |
| `Observation` | `(seriesId, period)` | Valor + estado |
| `QuerySpec` | `queryHash` | Consulta reproducible |
| `ResultSet` | `queryHash` | Respuesta normalizada |
| `Provenance` | — | Fuente, tabla, series, fechas |
| `Warning` | `code` | Límite declarado |
| `Citation` | — | Texto y URL para citar |
| `Attribution` | `licenseId` | Licencia y texto de atribución (CC BY 4.0) |
| `AiPlan` | `requestId` | Plan estructurado, sin datos |

## 6. Esquemas (IDL neutral; no decide framework)

### 6.1 Fuente y capacidades

```ts
type Level = "native" | "emulated" | "curated" | "unsupported" | "partial";

interface SourceDescriptor {
  id: string;                    // "ine"
  name: string;
  homepage: string;
  license: LicenseInfo;          // obligatorio
  capabilities: Capabilities;
  adapterVersion: string;
  health: "ok" | "degraded" | "down";
  lastCheckedAt: string;         // ISO-8601 UTC
}

interface LicenseInfo {
  id: string;                    // "ine-reuse" | "cc-by-4.0" | "unknown"
  name: string;
  url?: string;
  attributionRequired: boolean;
  redistributionAllowed: boolean | "unknown";
  checkedAt: string;
  notes?: string;
}

interface Capabilities {
  catalogSearch: Level;          // v0: "curated"
  dimensionFilter: Level;        // v0: "emulated"
  timeRange: Level;              // v0: "emulated"
  seriesMetadata: Level;         // v0: "partial"
  periodicitySupport: string[];  // v0: ["monthly"]
  maxSeriesPerQuery: number;     // v0: 50
  bulkExport: boolean;
  rateLimit?: { requestsPerMinute: number; source: "declared" | "observed" };
}
```

### 6.2 Catálogo

```ts
interface TableDescriptor {
  sourceId: string;
  tableId: string;
  operationId: string;
  title: string;
  description?: string;          // puede faltar (E3)
  periodicity: "monthly" | "annual" | "quarterly";
  coverage: { from: string; to?: string };
  variables: VariableRef[];
  seriesCount?: number;
  sourceUrl?: string;            // ficha oficial
  sourceModifiedAt?: string;     // Ultima_Modificacion
  tags: string[];
  curation: { level: "curated" | "auto"; reviewedAt?: string; notes?: string };
}

interface VariableRef { variableId: string; name: string; values?: ValueRef[]; }
interface ValueRef { valueId: string; label: string; code?: string; }
```

### 6.3 Serie

```ts
interface SeriesDescriptor {
  sourceId: string;
  tableId: string;
  seriesId: string;              // COD
  label: string;                 // nombre original, sin interpretar
  dimensions: DimensionRef[];    // [] si no se pudo derivar; INE: native vía ?tip=M
  dimensionMapping: "native" | "derived" | "curated" | "unresolved";
  unit: UnitRef | null;
  scale: { factor: number; label?: string };
  decimals: number | null;
  measure: "index" | "rate" | "count" | "value" | "unknown";
  periodicity: "monthly" | "annual" | "quarterly";
  coverage?: { from: string; to?: string };
}

interface DimensionRef {
  variableId: string;
  variable: string;
  valueId?: string;
  value: string;
}
interface UnitRef { code: string; label: string; symbol?: string; }
```

### 6.4 Consulta

```ts
interface QuerySpec {
  contract: "0.1";
  sourceId: string;
  tableId: string;
  series: string[];              // 1..maxSeriesPerQuery
  from?: string;                 // ISO date, inclusive
  to?: string;
  format: "long";
  includeSuppressed: false;      // v0: siempre false
}
```

### 6.5 Resultado

```ts
interface ResultSet {
  contract: "0.1";
  queryHash: string;             // sha256 del QuerySpec canónico
  status: "complete" | "partial" | "truncated" | "empty";
  source: { id: string; name: string; url: string };
  table: { id: string; title: string; operationId: string };
  series: SeriesResult[];
  warnings: Warning[];
  provenance: Provenance;
  citation: Citation;
  attribution: Attribution;      // enmienda P11 (licencia CC BY 4.0)
  cache: { hit: boolean; ageSeconds: number; ttlSeconds: number };
  limits: { rowsReturned: number; rowsAvailable?: number; truncated: boolean };
}

interface SeriesResult {
  seriesId: string;
  label: string;
  unit: UnitRef | null;
  scale: number;
  decimals: number | null;
  dimensions: DimensionRef[];    // enmienda P1 (PR 0)
  observations: Observation[];
}

interface Observation {
  period: { year: number; code: string; label: string; start: string };
  value: number | null;
  status: "observed" | "suppressed" | "missing" | "notApplicable";
}

interface Provenance {
  sourceId: string;
  tableId: string;
  seriesIds: string[];
  sourceUrl: string;
  retrievedAt: string;           // ISO UTC, siempre
  sourceModifiedAt?: string;
  datasetVersion?: string;
  adapterVersion: string;
}

interface Warning {
  code: "UNIT_UNKNOWN" | "DIMENSION_UNRESOLVED" | "COMPARABILITY_BREAK"
      | "STALE_DATA" | "PARTIAL_COVERAGE" | "SOURCE_LIMITATION"
      | "SERIES_UNAVAILABLE" | "NOT_PUBLISHABLE";    // SERIES_UNAVAILABLE: enmienda P2
  message: string;
  severity: "info" | "warning" | "blocking";
  scope?: { seriesId?: string; period?: string };
}

interface Citation {
  plain: string;                 // "INE. Tabla 24077. ... Consultado el 2026-12-08."
  url: string;                   // permalink propio
  sourceUrl: string;
  accessedAt: string;
}

interface Attribution {
  licenseId: string;             // "cc-by-4.0"
  licenseName: string;
  licenseUrl: string;
  text: string;                  // texto exigido por el Aviso Legal del INE
  required: boolean;
}
```

### 6.6 Error

```ts
interface ApiError {             // Content-Type: application/problem+json
  type: string;
  title: string;
  status: number;
  code: ErrorCode;
  detail: string;
  requestId: string;
  retryable: boolean;
  fieldErrors?: { field: string; code: string; message: string }[];
  retryAfterSeconds?: number;
}

type ErrorCode =
  | "INVALID_QUERY" | "NOT_FOUND" | "UNSUPPORTED_CAPABILITY" | "RESULT_TOO_LARGE"
  | "SOURCE_UNAVAILABLE" | "SOURCE_TIMEOUT" | "SOURCE_RATE_LIMITED"
  | "SOURCE_SCHEMA_CHANGED" | "PARTIAL_SOURCE_FAILURE"
  | "AI_BUDGET_EXCEEDED" | "AI_INVALID_OUTPUT"
  | "STALE_DATA_BLOCKED" | "INTERNAL";
```

### 6.7 IA (opcional, tras bandera)

```ts
interface AiPlanRequest {
  contract: "0.1";
  question: string;
  locale: "es";
  candidates: Candidate[];       // ≤12, generados por código
  maxOutputTokens: 300;
}

interface Candidate {
  seriesId: string; tableId: string; label: string;
  unit?: string; periodicity: "monthly"; coverage?: { from: string; to?: string };
}

interface AiPlanResponse {
  decision: "query" | "clarify" | "unsupported";
  query?: QuerySpec;
  clarification?: { question: string; options?: string[] };
  confidence: number;            // 0..1
  rationale?: string;            // ≤40 palabras, sin cifras
}
```

Reglas de validación, en este orden y todas obligatorias: esquema válido → `series` subconjunto de `candidates` → rango dentro de `coverage` → `tableId` del catálogo → `confidence ≥ 0,6`. Cualquier fallo ⇒ `clarify` o UI guiada.

**Proveedor (enmienda P12).** La implementación DEBE ser un cliente HTTP genérico compatible con la API de chat completions de OpenAI; el paquete no incluye SDK ni marca de proveedor. `AI_ENABLED=false` por defecto y, sin proveedor configurado, la app cumple P1–P5. La elección concreta de proveedor es del operador y no forma parte del contrato.

**Modo explicación** (segunda llamada, opcional): recibe solo agregados ya calculados (≤20 valores) y devuelve ≤120 palabras. Guarda numérica: se extraen todos los números del texto y cada uno **DEBE** aparecer en el conjunto de valores calculados (normalizando separadores y decimales); si falla, se devuelve la plantilla determinista.

## 7. Contrato de adaptador

Todo adaptador implementa, como mínimo:

| Método | Entrada | Salida | Errores propios |
|---|---|---|---|
| `describe()` | — | `SourceDescriptor` | `SOURCE_UNAVAILABLE` |
| `searchCatalog(q, cursor, limit)` | texto, paginación | `TableDescriptor[]` | `UNSUPPORTED_CAPABILITY` |
| `getTable(tableId)` | id | `TableDescriptor` | `NOT_FOUND` |
| `resolveSeries(tableId, selections?)` | dimensiones | `SeriesDescriptor[]` | `UNSUPPORTED_CAPABILITY` |
| `query(spec)` | `QuerySpec` | `ResultSet` | `INVALID_QUERY`, `SOURCE_*`, `RESULT_TOO_LARGE` |
| `health()` | — | estado + latencia | — |

Reglas:

- **A1.** Timeout de origen 10 s por petición; 8 s de presupuesto total de agregación.
- **A2.** Reintentos: máx. 2, solo en `SOURCE_UNAVAILABLE`, `SOURCE_TIMEOUT`, `SOURCE_RATE_LIMITED`, con backoff exponencial + jitter.
- **A3.** Concurrencia máxima contra la fuente: 4.
- **A4.** Redirecciones: máx. 3; se cachea la URL final.
- **A5.** Toda respuesta del adaptador pasa por el normalizador; ningún campo de la fuente llega al cliente sin mapear.
- **A6.** Los errores de origen se traducen a `ErrorCode`; se conserva el detalle en logs, no en la respuesta.
- **A7.** `health()` se consulta como máximo cada 5 minutos; su resultado no bloquea consultas.
- **A8.** Petición canónica de datos: `DATOS_SERIE/{cod}?nult=100000&tip=M`. El parámetro `nult` no forma parte del contrato (su semántica es inestable, H6).
- **A9.** Un 200 con `text/html` o un cuerpo no JSON es `SOURCE_SCHEMA_CHANGED`; un 404/500 en HTML se mapea por estado (H8).

## 8. Contrato HTTP

| Método | Ruta | Uso | Caché |
|---|---|---|---|
| GET | `/v0/health` | Estado propio + fuentes | no-store |
| GET | `/v0/sources` | Catálogo de fuentes y licencias | 1 h |
| GET | `/v0/catalog?q=&cursor=&limit=` | Búsqueda sobre catálogo curado | 5 min |
| GET | `/v0/catalog/{sourceId}/{tableId}` | Ficha de tabla | 1 h |
| GET | `/v0/series?tableId=&q=` | Series de una tabla | 5 min |
| POST | `/v0/query` | Ejecuta `QuerySpec` | 5 min + SWR |
| GET | `/v0/query/{hash}` | Reproduce una consulta | 5 min + SWR |
| GET | `/v0/query/{hash}/export.csv` | Exportación | 5 min |
| GET | `/v0/query/{hash}/citation` | Cita en texto plano | 5 min |
| POST | `/v0/ai/plan` | Plan asistido (bandera) | no-store |
| GET | `/v0/usage` | Consumo de cuota | no-store |

Reglas:

- **H1.** Errores en `application/problem+json`; `X-Request-Id` en toda respuesta y en logs.
- **H2.** `POST /v0/query` es idempotente por `queryHash`; el cuerpo se canonicaliza (claves ordenadas, sin campos vacíos).
- **H3.** Paginación por cursor opaco; `limit` máx. 50; sin `offset`.
- **H4.** Límite de tamaño: 5 MB o 50.000 filas por respuesta; al superarse, `413 RESULT_TOO_LARGE` con sugerencia de acotar.
- **H5.** Límite de peticiones: 60/min por IP general; 6/min por IP en IA; cabeceras `RateLimit-Limit`, `RateLimit-Remaining`, `RateLimit-Reset`; `429` con `Retry-After`.
- **H6.** `ETag` = `queryHash` + `datasetVersion`; `If-None-Match` devuelve `304`.
- **H7.** `Cache-Control: public, max-age=300, stale-while-revalidate=86400` para datos; nunca `immutable`.
- **H8.** El cliente DEBE enviar `X-Contract-Version: 0.1`; versión desconocida ⇒ `400 INVALID_QUERY`.

## 9. Caché y frescura

- **Clave:** `sha256(sourceId, tableId, series ordenadas, from, to, adapterVersion, contractVersion)`.
- **TTL por periodicidad:** mensual 24 h; trimestral 7 días; anual 30 días. Tope absoluto: 30 días.
- **`stale-while-revalidate`:** siempre; se sirve stale con `warning STALE_DATA` si `age > ttl`.
- **Invalidación:** cambio de `sourceModifiedAt` o de `datasetVersion`.
- **Prohibido:** servir una respuesta sin `retrievedAt`; presentar caché como dato recién consultado.
- **Frescura visible:** la UI muestra "Consultado el …" y, si existe, "Actualizado en origen el …".

## 10. Presupuesto y cuotas de IA

- Topes de §1.3.6 aplicados en servidor, no en cliente.
- Contabilidad por petición: `tokensIn`, `tokensOut`, `tokensCached`, `costUsd`, `calls`, `model`.
- Al superar cuota: `429 AI_BUDGET_EXCEEDED`, `fallback: "guided"`, y la UI sigue operativa.
- La IA se apaga con una variable de entorno; con ella apagada, **todas** las pruebas funcionales deben pasar.

## 11. Observabilidad

Métricas mínimas (nombre, tipo, etiquetas):

| Métrica | Tipo | Etiquetas |
|---|---|---|
| `query_total` | counter | `status`, `source`, `table` |
| `query_duration_seconds` | histogram | `cached` |
| `source_duration_seconds` | histogram | `source`, `outcome` |
| `cache_hit_ratio` | gauge | `source` |
| `result_rows` | histogram | `table` |
| `ai_tokens_total` | counter | `direction`, `model` |
| `ai_cost_usd_total` | counter | `model` |
| `ai_plan_valid_ratio` | gauge | — |
| `error_total` | counter | `code` |

Objetivos para la beta: p95 caché < 300 ms; p95 sin caché < 2,5 s (1 tabla) y < 5 s (3 tablas); disponibilidad ≥ 99 % mensual; tasa de error de origen < 2 %.

En la beta se añaden OpenTelemetry (trazas) y Sentry o GlitchTip (errores), con *scrubbing* de la pregunta de IA y sin PII. La pregunta no se registra por defecto.

## 12. Criterios de aceptación del contrato

Cada criterio se verifica con un test automatizado o con evidencia adjunta al PR.

| # | Criterio | Método |
|---|---|---|
| C1 | Los 3 fixtures de referencia producen golden files idénticos | Test de contrato |
| C2 | 100 % de observaciones con `provenance` completa | Test de propiedad |
| C3 | Unidad desconocida ⇒ `unit: null` + `UNIT_UNKNOWN` | Fixture sin unidad |
| C4 | Los 13 `ErrorCode` se mapean desde casos reales/simulados | Tabla de casos |
| C5 | `partial` y `truncated` se distinguen y se declaran | Fixture con fallo parcial; v0 no produce `truncated`: el exceso de filas es `413` |
| C6 | 301 seguido, máx. 3 redirecciones, timeout 10 s | Test de integración |
| C7 | Reintentos solo en códigos retryable, máx. 2 con jitter | Test con servidor falso |
| C8 | TTL, `ETag`, `304` y `STALE_DATA` correctos | Test de caché |
| C9 | Respuesta > 5 MB ⇒ `413` con sugerencia | Test de límite |
| C10 | Ninguna petición a la fuente desde el navegador | Revisión de red + CSP |
| C11 | Digesto ≤ 1.200 tokens p95, ≤ 12 candidatos, 0 observaciones | Test con tokenizer real |
| C12 | 100 % de salidas IA válidas en set de 50 preguntas; inválidas ⇒ fallback | Arnés de evaluación |
| C13 | Guarda numérica bloquea cifras inventadas en 4 casos adversariales | Test unitario |
| C14 | Con IA apagada, la app cumple P1–P6 | Prueba funcional |
| C15 | Reproducibilidad: mismo hash ⇒ mismo resultado salvo `retrievedAt`/`cache` | Test de determinismo |
| C16 | Versión desconocida ⇒ `400`; aditiva no rompe | Test de compatibilidad |
| C17 | `attribution` presente con CC BY 4.0 y texto no vacío; licencia ausente ⇒ `NOT_PUBLISHABLE` bloqueante | Fixture + caso con licencia desconocida |
| C18 | Fuente caída ⇒ error visible, nunca tabla vacía con estado `complete` | Test de fallo |
| C19 | PNG/SVG exportados incluyen atribución, fecha y `queryHash` | Test de export |
| C20 | CSV + `metadata.json` incluyen atribución y cita; el CSV no se rompe por metadatos | Test de export |
| C21 | El embed (si existe) muestra atribución y enlace a la fuente | Test E2E |

## 13. Versionado

- `0.1.0` en el campo `contract`; semver. La versión del documento (0.2.0) no cambia el campo mientras no cambie la forma.
- Cambios aditivos (campos opcionales, nuevos códigos de warning) no rompen.
- Cambios incompatibles ⇒ `1.0` con 90 días de solapamiento y cabeceras `Deprecation`/`Sunset`.
- El adaptador declara `adapterVersion` y un manifiesto con capacidades; el registro de fuentes rechaza manifiestos incompatibles.

---

## 14. Enmiendas aprobadas en PR 0

PR 0 (2026-12-10) ejecutó el contrato contra la API real con 16 respuestas grabadas,
3 golden files y 75 tests offline. Las enmiendas siguientes están aplicadas en el
código de referencia (`pr0/`) y en este documento.

| # | Cláusula | Cambio | Evidencia |
|---|---|---|---|
| P1 | §6.5 `SeriesResult` | añadido `dimensions` | H3 |
| P2 | §6.5 `Warning` | añadido `SERIES_UNAVAILABLE` | H5/H11 |
| P3 | §1.2 R3 | dimensiones nativas, filtrado por selección de series | H3/H8 |
| P4 | §6.3 | `dimensionMapping: native` en INE; nombre de variable curado | H3/H4 |
| P5 | §7 A8 | petición canónica `DATOS_SERIE/{cod}?nult=100000&tip=M` | H6 |
| P6 | §6.5 `period` | derivado de `Anyo` + código; `Fecha` solo comprobación | H9 |
| P7 | §7 A9 | HTML 404/500 y 200 no-JSON mapeados | H8 |
| P8 | §5 | tabla↔serie muchos-a-muchos | H5 |
| P9 | §12 C5 | v0 no produce `truncated`; exceso ⇒ `413` | decisión PR 0 |
| P10 | §12 C8/C11 | C8 parcial (sin `ETag`); C11 con tokenizer heurístico | límites PR 0 |
| P11 | §6.5 | añadido `attribution` (CC BY 4.0 + texto del Aviso Legal) | licencia confirmada |
| P12 | §6.7 e I13 | cliente IA genérico compatible-OpenAI, sin SDK ni marca; apagado por defecto | proveedor DeepSeek sin migración a Ollama |

**Estado de los criterios:** verdes C1–C4, C6, C7, C9, C13–C18; parciales C5, C8, C11;
diferidos C10 y C12. Detalle en `pr0/reports/pr0-findings.md`.

**Licencia resuelta (2026-12-10):** los datos del INE se reutilizan bajo CC BY 4.0 con
atribución. Toda respuesta incluye `attribution.text` con la fórmula acordada; si una
fuente no declara licencia, se mantiene `NOT_PUBLISHABLE` bloqueante (C17).

---

## 15. Decisión de forja y stack (0.2.0)

El 2026-12-12 los stakeholders eligen **GitHub** y se fija el stack práctico. No cambia la
forma del contrato: el campo `contract` sigue en `0.1`; cambia el documento (0.2.0) y las
decisiones de entrega.

| Ámbito | Decisión | Efecto |
|---|---|---|
| Forja | GitHub (repo público) | Actions, GHCR, Dependabot, CodeQL, branch protection |
| Licencia | AGPL-3.0-or-later | Copyleft de red; DCO sin CLA; docs CC BY-SA 4.0; datos CC BY 4.0 |
| Stack | TypeScript monorepo: Fastify + SvelteKit + PostgreSQL + Redis + ECharts | Un solo lenguaje y contrato compartido |
| Hosting | Fly.io (EU) + Neon + Upstash; VPS como alternativa | Beta rápida; coste 10–40 €/mes |
| Auth | Ninguna en beta | Cuotas por IP; OAuth más adelante |
| Observabilidad | OpenTelemetry + Sentry/GlitchTip | Errores y latencia con scrubbing |
| Gráficos | ECharts (línea, barra, área, dispersión, mapa coroplético) | Más potencia sin servicio de teselas |
| IA | Cliente genérico compatible-OpenAI; DeepSeek por entorno | Sin SDK ni marca; `AI_ENABLED=false` |
| Oferta | Beta gratuita de 12 semanas para 3 organizaciones ancla | Ver [docs/oferta-beta.md](docs/oferta-beta.md) |

**Consecuencias normativas:** P6, I14 y C19–C21 se añaden para que las exportaciones y el
embed conserven la atribución. El resto del contrato (procedencia, errores, presupuesto de
tokens, versionado) no cambia.

**Documento histórico:** [docs/savannah-y-stack.md](docs/savannah-y-stack.md) describe la
opción descartada; sus restricciones de licencia y dependencias ya no aplican.

---

# Parte III — Anexos

## A. Fixtures de referencia

| Fixture | Tabla | Uso | Comprobación |
|---|---|---|---|
| F1 pequeña | 24077 (IPC nacional, 1 serie) | Camino feliz, histórico largo | 790 observaciones, índice, mensual |
| F2 media | 24078 (IPC por CCAA, 20 series) | Multi-serie, dimensión territorial | 20 series, 298 puntos/serie con `tip=A` |
| F3 grande | 76141 (2.968 series) | Límites, tamaño, truncado | Subconjunto de 5 series + `maxSeriesPerQuery` |
| F4 rareza | 24078 con `?nult=1` | Semántica inestable (E7) | 0 puntos ⇒ no se usa `nult` |

## B. Mapeo de códigos (estado verificado)

| Campo | Estado | Regla |
|---|---|---|
| `periodicity` | Parcial | Resolver por **nombre** vía `TABLAS_OPERACION?det=2`; el id no es estable (E10) |
| `period` | Verificado solo mensual | Derivar de `Anyo` + `FK_Periodo` (10 = octubre); `Fecha` es medianoche local y solo se usa como comprobación ±1 h |
| `date` | Verificado | Epoch ms = medianoche local de Madrid (no UTC); no usar para construir el periodo |
| `unit` | Verificado | `FK_Unidad` ⇒ `/UNIDADES` (`{Id, Nombre, Abrev}`); si no existe ⇒ `null` |
| `scale` | Verificado | `FK_Escala` ⇒ `/ESCALAS` (`Factor` 1E0, 1E1…) |
| `decimals` | Verificado | Solo en `SERIES_TABLA`; `null` si la petición de metadatos falla |
| `measure` | Curado | No viene en la API; se etiqueta por tabla (`index`, `rate`, `count`, `value`) |
| `suppressed` | Verificado | `Secreto: true` ⇒ `status: "suppressed"` |

**Pendiente de verificar en PR 0 (bloqueante):** mapeo de periodo para periodicidades distintas de mensual, y comportamiento de `tip=A` con series suprimidas.

## C. Calculadora de coste

```
coste_consulta = (T_in/1e6)·p_in + (T_out/1e6)·p_out − (T_cache/1e6)·(p_in − p_cache)
coste_mensual  = consultas_mes · (0,7·0 + 0,3·coste_consulta) + infra
```

Parámetros de referencia (configurables): `p_in=0,30`, `p_out=1,20`, `p_cache=0,006` USD/M.

## D. Glosario

- **Serie:** conjunto de observaciones de una misma magnitud y dimensión; unidad atómica del contrato.
- **Digesto:** representación compacta y determinista del catálogo que se envía al modelo.
- **Respuesta verificada:** cifra mostrada con procedencia completa y cita reproducible.
- **Curaduría:** trabajo humano de mapear dimensiones, unidades, comparabilidad y licencia.
- **Degradación guiada:** la UI determinista que sustituye a la IA cuando se agota el presupuesto o falla la validación.

## E. Decisiones registradas

| # | Decisión | Alternativa descartada | Motivo |
|---|---|---|---|
| D1 | Serie como unidad de consulta | Tabla completa | E6, E7 |
| D2 | Filtros por selección de series | Filtrado por dimensiones | E8 |
| D3 | A1 (plan estructurado) | A2/A3 | §1.3 |
| D4 | v0 solo mensual | Multirperiodicidad | Reducir riesgo de mapeo |
| D5 | Catálogo curado en repositorio | Indexar 7.085 tablas | Plazo y calidad |
| D6 | Permalink con `queryHash` | Guardar consultas en base de datos | Simplicidad y reproducibilidad |
| D7 | IA tras bandera y apagada por defecto | IA en el camino principal | P4, coste, precisión |
| D8 | Caché de 24 h para mensual | Sin caché | R7 |
| D9 | Forma FK_ como canónica (`?tip=M`) | Forma T3_ (`?tip=A`) | H2/H3/H13 |
| D10 | Tabla y serie son muchos-a-muchos | Serie única por tabla | H5 |

## F. Checklist de congelación de v0.1.0

- [ ] C1–C18 en verde en CI.
- [ ] Fixtures F1–F4 con golden files revisados por una persona distinta de quien los generó.
- [x] Licencia del INE verificada y registrada en `LicenseInfo` (CC BY 4.0, 2026-12-10).
- [ ] Digesto medido con tokenizer real y presupuesto comprobado.
- [ ] Arnés de 50 preguntas etiquetado y ejecutado.
- [ ] Prueba con IA apagada y con fuente caída.
- [ ] Decisión de despliegue y autenticación tomada (§10 del plan).
- [ ] Revisión de accesibilidad mínima (teclado, contraste, lector de pantalla) en tabla y formulario.
