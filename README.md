# fcknews — datos públicos con fuente y cita

Aplicación web portable para explorar, visualizar y **citar** datos públicos, empezando por el
INE. Cada cifra se rastrea a su tabla, serie, unidad y fecha de consulta; cada consulta se
puede reproducir y exportar con la atribución de la fuente.

**Estado:** PR 0 completado; PR 1 en curso (monorepo, contrato TypeScript, API y web).
Forja y stack: GitHub + TypeScript.

## Documentos

| Documento | Qué contiene |
|---|---|
| [contrato-de-arranque-v0.md](contrato-de-arranque-v0.md) | Contrato de datos, presupuesto de tokens, criterios de aceptación (0.2.0) |
| [design-and-pr-plan.md](design-and-pr-plan.md) | Alcance, arquitectura y plan de PRs |
| [docs/stack-github.md](docs/stack-github.md) | Stack, CI, hosting, licencia y gráficos |
| [docs/oferta-beta.md](docs/oferta-beta.md) | Oferta de beta para las tres organizaciones ancla |
| [docs/handover-git-deploy.md](docs/handover-git-deploy.md) | Handover de git, GitHub, Fly, Neon y Upstash |
| [docs/interfaz-graficos-ia.md](docs/interfaz-graficos-ia.md) | Interfaz, gráficos y cliente de IA |
| [docs/savannah-y-stack.md](docs/savannah-y-stack.md) | Análisis histórico de la opción Savannah (descartada) |
| [guion-entrevistas-stakeholders.md](guion-entrevistas-stakeholders.md) | Guión de validación con stakeholders |
| [pr0/reports/pr0-findings.md](pr0/reports/pr0-findings.md) | Hallazgos de la API del INE y enmiendas al contrato |

## Monorepo (PR 1)

```bash
pnpm install
pnpm -r build
pnpm -r typecheck
pnpm -r test
pnpm --filter @fcknews/api dev   # API en :3000
pnpm --filter @fcknews/web dev   # web en :5173
```

- `apps/api` — Fastify 5, `/v0/health` y `/v0/sources`.
- `apps/web` — SvelteKit 2 / Svelte 5, página de estado con SSR.
- `packages/contract` — esquemas Zod y `queryHash` compartidos.
- `infra/compose.yaml` — PostgreSQL 17 y Redis 8 para desarrollo.
- `.github/workflows/ci.yml` — build, tipos y tests en cada PR.

## PR 0: qué hay ya

- Implementación de referencia en Python (solo stdlib) del contrato, el adaptador INE y las
  guardas de IA.
- 16 respuestas grabadas de la API, 3 *golden files* y **75 tests** que corren sin red.

```bash
cd pr0
make check        # 75 tests, sin red
make query        # consulta de ejemplo sobre fixtures
```

## Licencia

- **Código:** AGPL-3.0-or-later (texto pendiente de añadir en PR 1).
- **Datos del INE:** CC BY 4.0, con atribución obligatoria.
- **Documentación:** CC BY-SA 4.0.

## Aviso

El INE no avala ni es responsable del análisis derivado. Esta herramienta ayuda a localizar y
contextualizar evidencia; no determina causalidad ni sustituye el juicio periodístico,
académico o de *fact-checking*.
