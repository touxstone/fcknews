# PR 0 — Hallazgos y enmiendas al contrato

**Fecha:** 2026-12-10 · **Alcance:** tablas 24077, 24078 y 76141 del IPC
**Artefactos:** 16 respuestas grabadas (1.188.840 bytes), 3 golden files, 75 tests, 0 dependencias.
**Estado:** el contrato v0.1.0 se puede congelar con las enmiendas de la §4.

---

## 1. Resumen ejecutivo

1. El contrato **se sostiene**: las tres tablas se normalizan sin excepciones y los
   golden files son reproducibles.
2. La fuente es **más rica de lo que asumía el contrato** (`?tip=M` expone dimensiones
   nativas) y **más irregular** (`nult`, dos serializadores, errores en HTML).
3. La estrategia correcta es **una petición por serie** (`nult=100000&tip=M`) más una
   caché de metadatos por tabla; la tabla completa no escala (2.968 series, 724 KB).
4. **La licencia quedó resuelta el 2026-12-10:** CC BY 4.0 con atribución obligatoria.
   El contrato incorpora el bloque `attribution` y C17 pasa a verde.

---

## 2. Método

- Grabación con `scripts/record.py` contra `servicios.ine.es/wstempus/js/ES` (sin clave).
- Normalización con `ine_probe.normalize`; golden files con `scripts/freeze.py`.
- 75 tests offline (`python3 -m unittest discover`): contrato, normalización, cliente
  HTTP contra un origen falso, guardas de IA y caché.
- Toda cifra de este informe procede de las respuestas grabadas en `fixtures/raw/`.

---

## 3. Hallazgos

### H1 — La API cubre una parte del INE

Medido el 2026-12-08: 166 operaciones; **110 publican tablas y 56 no**; 7.085 tablas en total. 30 operaciones
sin descripción y 14 sin URL.
**Impacto:** el catálogo v0 es curado y declara lo que no cubre; no se promete cobertura.

### H2 — Dos serializadores para el mismo dato

| Petición | Forma | Campos de periodo | Supresión |
|---|---|---|---|
| `DATOS_TABLA/24077` | FK_ | `FK_Periodo: 10` | `Secreto` |
| `DATOS_TABLA/24077?tip=A` | T3_ | `T3_Periodo: "M10"` | **no existe** |

Tamaño: 31.163 B vs 35.866 B (+15 %). El normalizador soporta ambas, pero **v0 usa
siempre la forma FK_**: es la única que permite distinguir un valor suprimido de un
valor ausente.

### H3 — `?tip=M` añade dimensiones nativas

`DATOS_TABLA/24078?tip=M` pasa de 623.384 a 627.905 bytes (+0,7 %) y añade `MetaData`:

```json
[{"Id": 8997, "FK_Variable": 70, "Nombre": "Andalucía", "Codigo": "01"}, ...]
```

**Impacto:** `dimensionMapping` pasa de `curated` a `native`; el contrato gana
`SeriesResult.dimensions`. Los nombres de variable se curan (H4).

### H4 — `VARIABLES/{id}` ignora el id

Cinco peticiones con ids distintos (115, 70, 3, 762, 349) devuelven **la misma lista
de 879 entradas**. No sirve para resolver nombres de variable.
**Impacto:** mapa curado `{70: CCAA, 115: Provincias, 349: Total Nacional, 762: Grupo
COICOP, 3: Tipo de dato}`; si falta, `var:<id>`. Documentado en el catálogo.

### H5 — Tabla y serie son muchos-a-muchos

`IPC290751` (IPC nacional) aparece en las listas de series de 24077, 24078 y 76141.
**Impacto:** `provenance.tableId` es la tabla elegida por el usuario, no la única que
contiene la serie; el catálogo no puede deduplicar por serie ni asumir pertenencia.

### H6 — `nult` no es fiable

| Petición | Puntos por serie |
|---|---|
| `?nult=1` | 0 |
| `?nult=3` | 2 |
| `?nult=12` | 11 |
| sin parámetro o `nult=100000` | 298 (histórico completo) |

**Impacto:** prohibido usar `nult` como contrato. El adaptador pide siempre
`?nult=100000&tip=M` y un test verifica que ninguna petición de datos usa `nult=1`.

### H7 — Redirecciones 301 a la caché del INE

`SERIES_TABLA/*` y `DATOS_*` responden 301 a `/jsCache/ES/...`. El cliente sigue hasta
3 redirecciones, cuenta y cachea la URL final.

### H8 — Los errores no son JSON

404 y 500 devuelven HTML (`text/html`, ~19 KB). Un 200 con HTML es un cambio de esquema.
**Impacto:** comprobación de `Content-Type` + cuerpo; `SOURCE_SCHEMA_CHANGED` si llega
HTML con 200.

### H9 — Las fechas son medianoche local, no UTC

Verificado: 2002-01 → `1009839600000`; 2026-10 → `1790805600000`, que corresponden a
medianoche de Madrid (CET/CEST).
**Impacto:** el periodo se construye con `Anyo` + código; `Fecha` solo se usa como
comprobación (±1 h por cambio de hora) y su discrepancia genera aviso.

### H10 — La tabla promete más historia de la que sirve

La tabla 24077 se titula "Series desde enero de 1961"; la API sirve **2002-01 a 2026-10**
(298 puntos). Hay que declararlo: es la primera promesa de comparabilidad que se rompe
si no se advierte.

### H11 — Volumen: por serie, no por tabla

- 76141: 2.968 series y 724 KB solo de metadatos.
- Una serie: ~31,4 KB con histórico completo.
- 24078 completa: 623 KB.
**Impacto:** estrategia por serie con concurrencia 4 y tope de 50 series; la tabla
completa no se descarga nunca.

### H12 — Los decimales solo están en `SERIES_TABLA`

`DATOS_SERIE?...&tip=M` no incluye `Decimales`; `SERIES_TABLA/24078` sí.
**Impacto:** una petición de metadatos por tabla y TTL (24 h); para 76141 son 724 KB
que se pagan una vez por ventana de caché. Si falla, `decimals: null` y aviso.

### H13 — La supresión solo existe en la forma FK_

`Secreto` no aparece en `?tip=A`. Sin él no se puede distinguir "dato no publicado" de
"dato ausente". Refuerza H2.

### H14 — Códigos y orden

`FK_Unidad` 133 = "Índice"; `FK_Escala` 1 = factor 1E0; 255 unidades y 28 escalas.
La fuente devuelve las observaciones **descendentes**; el contrato las exige ascendentes.
**Impacto:** ordenación + detección de duplicados en la normalización.

### H15 — Sin CORS (confirmado)

No hay `Access-Control-Allow-Origin`; el navegador no puede llamar al INE.
**Impacto:** el backend no es una decisión de seguridad, es un requisito.

### Licencia y atribución (resuelta)

Los datos del INE se reutilizan bajo **CC BY 4.0**. La atribución se emite en la raíz
del `ResultSet`:

```json
"attribution": {
  "licenseId": "cc-by-4.0",
  "licenseName": "Creative Commons Attribution 4.0 International",
  "licenseUrl": "https://creativecommons.org/licenses/by/4.0/",
  "text": "Fuente: Instituto Nacional de Estadística (INE) — Índice de Precios de Consumo (IPC). Datos extraídos el 10/12/2026 y reutilizados bajo licencia CC BY 4.0. El INE no avala ni es responsable del análisis derivado.",
  "required": true
}
```

La plantilla se compone en el backend (no en el cliente) para que ninguna interfaz pueda
omitirla. Si una fuente no declara licencia, se mantiene el aviso `NOT_PUBLISHABLE`.

---

## 4. Enmiendas al contrato (para congelar 0.1.1)

| # | Cláusula | Cambio | Motivo |
|---|---|---|---|
| P1 | §6.5 `SeriesResult` | añadir `dimensions: DimensionRef[]` | H3: el resultado debe ser autodescriptivo |
| P2 | §6.5 `Warning` | añadir `SERIES_UNAVAILABLE` | H5/H11: fallo parcial de una serie debe ser visible |
| P3 | §1.2 R3 | "no hay filtrado nativo; las dimensiones son nativas (`tip=M`) y se filtran seleccionando series" | H3/H8 |
| P4 | §6.3 `dimensionMapping` | `native` para INE; nombre de variable curado si falta | H3/H4 |
| P5 | §7 A4 | petición canónica `DATOS_SERIE/{cod}?nult=100000&tip=M`; prohibido `nult` | H6 |
| P6 | §6.5 `Observation.period` | derivar de `Anyo` + código; `Fecha` solo comprobación ±1 h | H9 |
| P7 | §7 A6 | mapear HTML 404/500 y 200 no-JSON | H8 |
| P8 | §5 | documentar tabla↔serie muchos-a-muchos | H5 |
| P9 | §12 C5 | `truncated` no se produce en v0; el exceso de filas es `413` | decisión PR 0 |
| P10 | §12 C8/C11 | C8 parcial (sin `ETag`) y C11 con tokenizer heurístico | límites de PR 0 |

Estas enmiendas ya están aplicadas en el código y en los golden files; el documento
[`contrato-de-arranque-v0.md`](../contrato-de-arranque-v0.md) las recoge en su §14.

---

## 5. Cobertura de criterios

| Estado | Criterios |
|---|---|
| ✅ Verdes | C1, C2, C3, C4, C6, C7, C9, C13, C14, C15, C16, C17, C18 |
| ⚠️ Parciales | C5 (`partial` sí, `truncated` no), C8 (TTL sí, `ETag` no), C11 (tokenizer heurístico) |
| ⏭️ Diferidos | C10 (test de navegador), C12 (IA, PR 7) |

Suite: **75 tests, 0 fallos, ~0,9 s**, sin red.

---

## 6. Decisiones que necesitan aprobación

1. **Congelar el contrato 0.1.0 con P1–P10.** Si se aprueba, el siguiente cambio de
   forma rompe compatibilidad y exige `1.0`.
2. **Estrategia de decimales:** aceptar la petición de 724 KB de `SERIES_TABLA` para
   76141 (recomendado, TTL 24 h) o devolver `decimals: null` en esa tabla.
3. **Tope de 50 series por consulta** y concurrencia 4: confirmar o ajustar.
4. ~~Licencia del INE~~: **resuelta** (CC BY 4.0, 2026-12-10); solo queda mantener el
   texto de atribución si el Aviso Legal cambia.
5. **Stack:** PR 0 es una referencia en Python, no una decisión. El contrato es neutral;
   la elección sigue abierta (§10 del plan).

---

## 7. Riesgos residuales

- **Metadatos de 76141:** 724 KB por ventana de caché; si el TTL se acorta, el coste
  de origen sube.
- **Cincuenta series:** ~1,6 MB y 50 peticiones por consulta; la caché por serie es
  obligatoria en PR 1.
- **Nombres de variable curados:** pueden quedar obsoletos si el INE renombra.
- **Tokenizador heurístico:** el presupuesto de 1.200 tokens del digesto no es
  verificable hasta usar el tokenizer real.
- **Atribución:** omitir el texto (operación, fecha, CC BY 4.0, no aval) incumple la
  licencia, no solo la promesa P1.

---

## 8. Siguiente paso (PR 1)

1. Capa HTTP propia con `ETag`/`304`, `Cache-Control` y cuotas (C8 completo).
2. Caché persistente por `queryHash` y por serie; invalidación por `sourceModifiedAt`.
3. Tokenizer real en CI y arnés de 50 preguntas (C11/C12 cuando exista IA).
4. Despliegue y decisión de autenticación (§10 del plan).
5. Segunda periodicidad (anual, padrón) como prueba de extensibilidad del contrato.
