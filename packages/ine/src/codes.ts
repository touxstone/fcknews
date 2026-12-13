export interface UnitRef {
  code: string;
  label: string;
  symbol: string | null;
}

export interface Period {
  year: number;
  code: string;
  label: string;
  start: string;
}

export function parseUnits(payload: unknown): Record<string, UnitRef> {
  const units: Record<string, UnitRef> = {};
  if (!Array.isArray(payload)) throw new Error('UNIDADES no es una lista');
  for (const item of payload as Record<string, unknown>[]) {
    const id = String(item.Id);
    units[id] = {
      code: id,
      label: String(item.Nombre ?? '').trim(),
      symbol: item.Abrev ? String(item.Abrev) : null,
    };
  }
  return units;
}

export function parseScales(payload: unknown): Record<string, number> {
  const scales: Record<string, number> = {};
  if (!Array.isArray(payload)) throw new Error('ESCALAS no es una lista');
  for (const item of payload as Record<string, unknown>[]) {
    const factor = Number(item.Factor);
    if (Number.isFinite(factor)) scales[String(item.Id)] = factor;
  }
  return scales;
}

function monthFromObservation(obs: Record<string, unknown>): number {
  const raw = obs.FK_Periodo ?? obs.T3_Periodo;
  if (raw === undefined || raw === null) {
    throw new Error('Observación sin código de periodo');
  }
  if (typeof raw === 'number') return raw;
  if (typeof raw === 'string' && /^M\d+$/i.test(raw)) return Number(raw.slice(1));
  throw new Error(`Periodicidad no soportada en v0: ${String(raw)}`);
}

export function periodFromObservation(obs: Record<string, unknown>): Period {
  const year = obs.Anyo;
  if (typeof year !== 'number' || !Number.isInteger(year)) {
    throw new Error("Observación sin 'Anyo' entero");
  }
  const month = monthFromObservation(obs);
  if (month < 1 || month > 12) throw new Error(`Mes fuera de rango: ${month}`);
  const mm = String(month).padStart(2, '0');
  return {
    year,
    code: String(month),
    label: `${year}-${mm}`,
    start: `${year}-${mm}-01`,
  };
}

export function fechaMs(value: unknown): number | null {
  if (typeof value === 'number') return value;
  if (typeof value === 'string') {
    const parsed = Date.parse(value);
    return Number.isNaN(parsed) ? null : parsed;
  }
  return null;
}

/** El INE codifica la medianoche local de Madrid; tolerancia amplia por DST. */
export function fechaMatchesPeriod(value: unknown, year: number, month: number): boolean {
  const got = fechaMs(value);
  if (got === null) return false;
  const expected = Date.UTC(year, month - 1, 1);
  return Math.abs(got - expected) <= 3 * 3_600_000;
}

export function shapeOf(raw: Record<string, unknown>): 'fk' | 't3' {
  return 'T3_Unidad' in raw || 'T3_Escala' in raw ? 't3' : 'fk';
}
