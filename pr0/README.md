# PR 0 — Validación del contrato de arranque

Implementación de referencia para congelar el [contrato v0](../contrato-de-arranque-v0.md)
antes de escribir el backend definitivo. **No decide stack**: es Python 3.12 con
biblioteca estándar, elegido para que el PR 0 se pueda ejecutar y revisar sin instalar nada.

## Qué demuestra

- **3 fixtures reales** del INE (tablas 24077, 24078 y 76141) normalizadas al
  `ResultSet` del contrato, con *golden files* versionados.
- **75 tests** que se ejecutan sin red y cubren C1–C9 y C11–C18 (ver cobertura abajo).
- Las rarezas del origen están encapsuladas y documentadas en
  [`reports/pr0-findings.md`](reports/pr0-findings.md), no repartidas por el código.
- La consulta funciona **sin IA** (A0) y la IA, cuando exista, solo verá el digesto
  (≤1.200 tokens) y nunca observaciones.
- Toda respuesta incluye el bloque `attribution` con la licencia **CC BY 4.0** y el
  texto exigido por el Aviso Legal del INE.

## Cómo ejecutar

```bash
cd pr0

# Suite completa, sin red (75 tests)
make check
# o directamente:
python3 -m unittest discover -v

# Consulta de ejemplo contra las respuestas grabadas
python3 scripts/query.py --table 24078 --series IPC290751 IPC293660 --from 2025-01-01

# La misma consulta contra la API real (requiere red)
python3 scripts/query.py --table 24077 --series IPC290751 --live

# Regrabar fixtures (red) y regenerar golden files
python3 scripts/record.py
python3 scripts/freeze.py
```

Requisitos: Python ≥ 3.11 (usa `zoneinfo`). Sin dependencias externas.

## Estructura

```
pr0/
├── ine_probe/
│   ├── adapter.py      # contrato de adaptador (§7)
│   ├── catalog.py      # catálogo curado del piloto + licencia
│   ├── client.py       # HTTP con redirecciones/reintentos/tamaño + FixtureClient
│   ├── codes.py        # unidades, escalas, periodos, fechas
│   ├── contract.py     # errores, validación, hash, invariantes
│   ├── normalize.py    # serie cruda -> SeriesResult
│   ├── cache.py        # TTL mínimo (§9)
│   ├── guards.py       # digesto y guarda numérica (§6.7)
│   └── settings.py     # topes del contrato
├── scripts/
│   ├── record.py       # graba fixtures de la API real
│   ├── freeze.py       # genera golden files
│   └── query.py        # CLI de consulta
├── tests/              # 75 tests (unittest)
├── fixtures/
│   ├── raw/            # 16 respuestas crudas (1,2 MB)
│   ├── golden/         # 3 ResultSet congelados (560 KB)
│   └── manifest.json   # hashes, URLs finales, redirecciones, fecha de grabación
└── reports/
    └── pr0-findings.md # hallazgos y enmiendas propuestas al contrato
```

## Cobertura de los criterios de aceptación

| # | Criterio | Estado en PR 0 |
|---|---|---|
| C1 | Fixtures → golden idénticos | ✅ 3/3 |
| C2 | Procedencia completa | ✅ |
| C3 | Unidad desconocida declarada | ✅ |
| C4 | Mapeo de errores | ✅ (tabla + cliente; 8 códigos ejercitados) |
| C5 | `partial` vs `truncated` | ⚠️ `partial` sí; `truncated` no se produce (413 por diseño) |
| C6 | Redirecciones y timeout | ✅ |
| C7 | Reintentos solo en códigos reintentables | ✅ |
| C8 | TTL y frescura | ⚠️ TTL sí; `ETag`/`304` requiere capa HTTP (PR 1) |
| C9 | Límite de tamaño | ✅ |
| C10 | Sin llamadas del navegador al origen | ✅ por arquitectura; sin test de navegador |
| C11 | Digesto ≤ 1.200 tokens | ⚠️ con tokenizer heurístico; falta el real |
| C12 | 100 % de salidas IA válidas en 50 preguntas | ⏭️ PR 7 (no hay IA en PR 0) |
| C13 | Guarda numérica | ✅ 6 casos, incluidos adversarios |
| C14 | La app funciona sin IA | ✅ |
| C15 | Reproducibilidad | ✅ hash y resultado |
| C16 | Versión de contrato | ✅ |
| C17 | Licencia y atribución; ausencia ⇒ no publicable | ✅ CC BY 4.0 + bloque `attribution` |
| C18 | Fuente caída ⇒ error visible | ✅ |

## Límites conocidos

- **No es el backend**: no hay capa HTTP propia, ni ETag/304, ni autenticación.
- **Tokenizador heurístico** (`chars / 3.5`); el contrato exige el tokenizer real en CI.
- **Licencia**: CC BY 4.0 confirmada (2026-12-10); la atribución es obligatoria y va en
  `attribution.text`. Si una fuente no declara licencia, se mantiene `NOT_PUBLISHABLE`.
- **Solo periodicidad mensual** y tres tablas del IPC; la segunda periodicidad
  (anual, padrón) es el criterio de extensibilidad del contrato.
- **Sin caché persistente** ni concurrencia entre peticiones: el adaptador cachea
  metadatos en memoria durante el proceso.
