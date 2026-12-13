# Diseño y plan de implementación

**Proyecto:** Aplicación web portable para explorar y visualizar datos públicos  
**Estado:** PR 0 completado; PR 1 en curso (monorepo, contrato TypeScript, API y web)  
**Objetivo inicial:** Aplicación web desplegable, instalable en móvil y conectada a internet. El acceso a los datos requiere conexión; no se plantea modo offline para consultas.

> **Documentos asociados:** el contrato de datos, el presupuesto de tokens y los criterios de aceptación de arranque están en [contrato-de-arranque-v0.md](contrato-de-arranque-v0.md); el guión de validación con stakeholders, en [guion-entrevistas-stakeholders.md](guion-entrevistas-stakeholders.md); el stack y la entrega en GitHub, en [docs/stack-github.md](docs/stack-github.md); la oferta de beta, en [docs/oferta-beta.md](docs/oferta-beta.md); la resolución de interfaz, gráficos e IA, en [docs/interfaz-graficos-ia.md](docs/interfaz-graficos-ia.md); el análisis de Savannah queda como histórico en [docs/savannah-y-stack.md](docs/savannah-y-stack.md). En caso de conflicto entre este plan y el contrato, prevalece el contrato.

## 1. Resumen

Construir una aplicación independiente de LibreChat para explorar datos públicos, comenzando por el INE. La aplicación ofrecerá búsquedas y filtros guiados, visualizaciones reproducibles y referencias verificables a las fuentes.

La arquitectura permitirá incorporar fuentes mediante adaptadores, incluidos conectores basados en MCP. La interfaz móvil será una PWA; las consultas y los conectores se ejecutarán en el backend.

La IA será opcional: podrá ayudar a interpretar preguntas y explicar resultados, pero no será necesaria para buscar, consultar, calcular o visualizar datos.

## 2. Contrato funcional propuesto

La aplicación permitirá:

1. Encontrar indicadores y conjuntos de datos de las fuentes habilitadas.
2. Consultar los filtros soportados por cada fuente, como periodo y territorio.
3. Mostrar los resultados en tablas y gráficos generados por la aplicación.
4. Informar fuente, definición disponible, unidad, periodo, ámbito geográfico y fecha de consulta.
5. Compartir o exportar los parámetros y resultados para facilitar su reproducción.
6. Señalar consultas no soportadas, ambigüedades, datos ausentes y límites de comparabilidad.

La aplicación ayuda a localizar y contextualizar evidencia; no determina por sí sola causalidad ni reemplaza el juicio periodístico, académico o de fact-checking.

## 3. Promesa ilustrativa

> Explora datos públicos, visualiza lo que muestran y sigue cada cifra hasta su fuente.

No se prometerá cobertura universal, resultados instantáneos ni verificación automática. La cobertura, disponibilidad y actualidad dependen de cada proveedor.

## 4. Usuarios

- **Periodistas:** comprobar cifras, consultar contexto territorial o temporal y exportar referencias.
- **Académicos de ciencias sociales:** explorar variables, conocer definiciones y reproducir consultas.
- **Estudiantes:** entender indicadores, unidades y límites de interpretación.
- **Lectores de noticias:** explorar una afirmación y acceder a los datos originales.
- **Fact-checkers:** encontrar evidencia pertinente y conservar una consulta auditable.

## 5. Arquitectura lógica

```text
PWA / aplicación web adaptable
              │
          API propia
              │
Servicio de consultas y normalización
       ┌──────┴─────────┐
 Catálogo de fuentes   Adaptadores
                      ├─ API directa
                      ├─ MCP
                      └─ ficheros, si procede
              │
       Fuentes públicas
```

La interfaz solo se comunica con la API propia. Los adaptadores se ejecutan en el backend, que valida parámetros, consulta las fuentes y devuelve un formato común. Los secretos de proveedores no se incluyen en el cliente móvil.

MCP será una opción de integración, no el contrato interno de la aplicación. Cada adaptador expondrá únicamente las capacidades que realmente soporte; la app no asumirá que todos los servidores MCP ofrecen búsquedas, filtros o metadatos equivalentes.

### Contrato mínimo de un adaptador

Un adaptador debe poder declarar:

- identificador y nombre de la fuente;
- capacidades disponibles;
- forma de localizar conjuntos e indicadores;
- parámetros y filtros válidos;
- método de consulta;
- metadatos, atribución y licencia disponibles;
- errores, límites y estado de disponibilidad.

Los resultados normalizados incluirán valores, unidad cuando se conozca, dimensiones, referencia de origen y fecha de consulta. Si falta un dato de procedencia, se indicará explícitamente.

## 6. Uso de IA y control de tokens

La IA no recibirá el catálogo completo ni datos innecesarios. El flujo recomendado es:

1. Buscar y filtrar fuentes mediante código normal.
2. Presentar al modelo solo una selección pequeña y pertinente, si hace falta interpretar lenguaje natural.
3. Solicitar parámetros estructurados y validados.
4. Consultar y transformar los datos en el backend.
5. Generar gráficos con componentes deterministas de la aplicación.

El usuario podrá realizar consultas guiadas sin IA. Las explicaciones generadas se identificarán como tales y estarán vinculadas a los datos visibles.

## 7. Experiencia web y móvil

- La aplicación se desplegará en una URL HTTPS.
- La interfaz será adaptable a escritorio y móvil.
- La PWA podrá instalarse desde el navegador en dispositivos compatibles.
- Las consultas y los gráficos basados en datos nuevos requerirán conexión.
- Se podrá mostrar un estado claro de “sin conexión”; no se presentarán datos antiguos como si fueran actuales.
- Si más adelante se requieren capacidades nativas específicas, se evaluará una app nativa o un contenedor móvil.

## 8. Plan propuesto de PRs

### PR 0 — Contrato congelado y fixtures

- Ejecutar el contrato contra la API real y congelar `contrato-de-arranque-v0.md` (0.1.0 de datos; 0.2.0 de entrega).
- Grabar fixtures de tres tablas del IPC, generar golden files y montar los tests C1–C18.
- Documentar las rarezas del origen y las enmiendas al contrato.

**Aceptación:** 75 tests en verde sin red; 3 golden files reproducibles; licencia de la fuente identificada (CC BY 4.0, con atribución en la respuesta).

### PR 1 — Esqueleto desplegable y contrato de datos

- Monorepo pnpm: `apps/web` (SvelteKit 2 + Svelte 5), `apps/api` (Fastify 5 + Zod + Drizzle), `packages/contract` (esquemas Zod y tipos), `packages/ine` (adaptador portado de PR 0).
- PostgreSQL 17 y Redis 8/Valkey con Docker Compose; migraciones con Drizzle.
- `GET /v0/health`, configuración por entorno, `LICENSE` AGPL-3.0-or-later, DCO y plantillas de contribución.
- CI en GitHub Actions: lint, typecheck, unitarios, contrato, build; imagen en GHCR.
- Despliegue de staging en Fly.io (EU) + Neon + Upstash.

**Aceptación:** CI en verde en `main`; staging responde a `/v0/health`; sin secretos en el cliente; la app sirve una consulta real de `IPC290751` contra fixtures y contra la API.

### PR 2 — Registro de fuentes y adaptador de ejemplo

- Añadir el registro de fuentes.
- Definir la interfaz de adaptador y capacidades.
- Implementar un adaptador de prueba con datos fijos.
- Añadir pruebas de contrato y errores previsibles.

**Aceptación:** puede añadirse una fuente de ejemplo sin modificar la lógica de visualización.

### PR 3 — Adaptador INE

- Implementar la primera integración real con la fuente seleccionada.
- Validar periodos, geografía, indicadores y filtros.
- Conservar metadatos, atribución, fecha de consulta y límites.
- Añadir pruebas con respuestas simuladas y casos de error.

**Aceptación:** una consulta de alcance acotado devuelve resultados reproducibles y referencias visibles al origen.

### PR 4 — Explorador, tablas y visualizaciones

*(Stack y criterios de gráficos en [docs/interfaz-graficos-ia.md](docs/interfaz-graficos-ia.md).)*

- Implementar búsqueda o selección guiada de indicadores.
- Mostrar filtros válidos, tabla y gráficos con ECharts: línea, barra, barra apilada, área, dispersión y mapa coroplético (GeoJSON de INE/GISCO).
- Incorporar estados de carga, ausencia de datos y error de fuente.
- Asegurar que fuente, unidad, periodo, escala y ámbito acompañen cada gráfico.
- Exportar PNG/SVG con atribución y `queryHash`, y CSV + `metadata.json`.
- Cumplir C19–C21 y accesibilidad AA (tabla alternativa, teclado, contraste).

**Aceptación:** el usuario puede inspeccionar los datos subyacentes, rastrear el origen de una visualización y exportarla con la atribución intacta.

### PR 5 — PWA e instalación móvil

- Añadir manifiesto, iconos y criterios de instalación PWA con `@vite-pwa/sveltekit` + Workbox.
- Validar el diseño en pantallas móviles (44 px, contraste AA).
- Añadir tratamiento explícito de pérdida de conexión.
- No cachear consultas como si fueran datos actuales: el SW solo cachea el shell.
- (Opcional, post-MVP) embed en iframe con atribución y enlace.

**Aceptación:** la app se instala en dispositivos compatibles, funciona sin conexión solo el shell y deja claro que las consultas requieren red.

### PR 6 — Adaptador MCP y segunda fuente piloto

- Implementar un adaptador MCP en el backend, aislado tras el contrato común.
- Probarlo con una fuente y capacidades concretas, no con herramientas arbitrarias.
- Fijar y documentar versiones y requisitos de ejecución del conector.
- Revisar autenticación, permisos, límites y errores.

**Aceptación:** se incorpora una fuente MCP sin cambios específicos en la interfaz ni exposición del protocolo MCP al cliente.

### PR 7 — Asistencia de lenguaje natural opcional

*(Cliente IA genérico y encaje con Savannah en [docs/interfaz-graficos-ia.md](docs/interfaz-graficos-ia.md) §7–§8.)*

- Añadir un `Planner` tras una interfaz reemplazable con un cliente HTTP genérico compatible con OpenAI; DeepSeek se configura por entorno (`AI_BASE_URL`, `AI_API_KEY`, `AI_MODEL`), sin SDK ni marca en el paquete.
- `AI_ENABLED=false` por defecto; sin proveedor, la app cumple P1–P6.
- Limitar el contexto al digesto (≤1.200 tokens) y validar estrictamente la salida estructurada.
- Medir tokens, latencia y tasa de consultas válidas; tope por sesión/IP y *kill switch*.

**Aceptación:** la app sigue funcionando sin IA; las respuestas del modelo no pueden introducir valores que no estén en los resultados consultados; con el proveedor caído, se degrada a UI guiada.

## 9. Criterios transversales de calidad

- Toda cifra visible debe poder vincularse a una fuente y a los parámetros de consulta.
- Los errores de fuente deben ser visibles y no convertirse en respuestas vacías con apariencia de éxito.
- Las pruebas deben cubrir datos ausentes, filtros inválidos, cambios de disponibilidad y errores de conectores.
- Las licencias y requisitos de atribución deben revisarse antes de publicar cada fuente y en cada exportación (PNG, SVG, CSV, embed).
- El rendimiento, coste de IA y límites de consulta se medirán antes de establecer objetivos numéricos de servicio.
- La auditoría de dependencias y licencias se ejecuta en CI antes de cada release.

## 10. Decisiones antes de implementar

| # | Decisión | Estado |
|---|---|---|
| 1 | Framework de frontend y backend | **Resuelto:** TypeScript; SvelteKit + Fastify (`docs/stack-github.md`) |
| 2 | Entorno de despliegue y autenticación | **Propuesto:** Fly.io (EU) + Neon + Upstash; sin cuentas en beta; OAuth más adelante |
| 3 | Primer indicador y caso de uso | **Resuelto:** IPC, tablas 24077/24078/76141 |
| 4 | Conector MCP concreto | **Pendiente**; opcional y fuera del MVP |
| 5 | Caché y frescura | **Resuelto:** contrato §9 (TTL por periodicidad, por consulta y por serie) |
| 6 | Licencia, atribución y exportación | **Resuelto:** datos CC BY 4.0; código AGPL-3.0-or-later; exportaciones con atribución (P6/I14/C19–C21) |
| 7 | Forja y control de versiones | **Resuelto:** GitHub; CI Actions, GHCR, Dependabot/CodeQL |
| 8 | Oferta de beta y organizaciones ancla | **Borrador:** `docs/oferta-beta.md`; faltan las tres aceptaciones |

Los puntos 2 y 8 son los únicos que bloquean el arranque de la beta, no el desarrollo de PR 1.


El plan está ordenado para validar primero el contrato y el despliegue web, luego la integración y experiencia de datos, después MCP y finalmente la IA opcional. 