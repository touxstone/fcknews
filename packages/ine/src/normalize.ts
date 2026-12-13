import type { DimensionRef, Observation, SeriesResult, Warning } from '@fcknews/contract';
import type { TableDescriptor } from './catalog.js';
import {
  fechaMatchesPeriod,
  periodFromObservation,
  type Period,
  type UnitRef,
} from './codes.js';

export interface NormalizedSeries {
  series: SeriesResult;
  warnings: Warning[];
}

function dimensionsOf(
  raw: Record<string, unknown>,
  table: TableDescriptor,
): DimensionRef[] {
  const meta = Array.isArray(raw.MetaData) ? (raw.MetaData as Record<string, unknown>[]) : [];
  return meta.map((item) => {
    const variableId = String(item.FK_Variable);
    return {
      variableId,
      variable: table.variableNames[variableId] ?? `var:${variableId}`,
      valueId: String(item.Id),
      value: String(item.Nombre ?? '').trim(),
    };
  });
}

export function normalizeSeries(
  raw: Record<string, unknown>,
  table: TableDescriptor,
  units: Record<string, UnitRef>,
  scales: Record<string, number>,
  meta?: Record<string, unknown>,
): NormalizedSeries {
  if (!raw.COD) throw new Error('Serie sin identificador COD');
  const seriesId = String(raw.COD);
  const label = String(raw.Nombre ?? '').trim();
  const warnings: Warning[] = [];

  const unitId = raw.FK_Unidad ?? raw.T3_Unidad;
  const unit = unitId !== undefined && unitId !== null ? units[String(unitId)] ?? null : null;
  if (!unit) {
    warnings.push({
      code: 'UNIT_UNKNOWN',
      severity: 'warning',
      message: `Unidad desconocida (id=${String(unitId)})`,
      scope: { seriesId },
    });
  }

  const scaleId = raw.FK_Escala ?? raw.T3_Escala;
  const scale = scaleId !== undefined && scaleId !== null ? scales[String(scaleId)] ?? 1 : 1;
  const decimals = typeof meta?.Decimales === 'number' ? meta.Decimales : null;

  const dimensions = dimensionsOf(raw, table);
  if (dimensions.length === 0) {
    warnings.push({
      code: 'DIMENSION_UNRESOLVED',
      severity: 'info',
      message:
        'La respuesta no incluye MetaData; las dimensiones no se pueden declarar (usar ?tip=M).',
      scope: { seriesId },
    });
  }

  const data = Array.isArray(raw.Data) ? (raw.Data as Record<string, unknown>[]) : [];
  const observations: Observation[] = [];
  let fechaMismatch = false;

  for (const item of data) {
    const period: Period = periodFromObservation(item);
    if (!fechaMismatch && 'Fecha' in item && !fechaMatchesPeriod(item.Fecha, period.year, Number(period.code))) {
      fechaMismatch = true;
    }

    let status: Observation['status'];
    let value: number | null;
    if (item.Secreto === true) {
      status = 'suppressed';
      value = null;
    } else if (item.Valor === null || item.Valor === undefined) {
      status = 'missing';
      value = null;
    } else if (typeof item.Valor === 'number') {
      status = 'observed';
      value = item.Valor;
    } else {
      throw new Error(`Valor no numérico en ${seriesId} ${period.label}`);
    }

    observations.push({ period, value, status });
  }

  observations.sort(
    (a, b) => a.period.year - b.period.year || Number(a.period.code) - Number(b.period.code),
  );
  const seen = new Set<string>();
  for (const obs of observations) {
    const key = obs.period.label;
    if (seen.has(key)) throw new Error(`Periodo duplicado en ${seriesId}: ${key}`);
    seen.add(key);
  }

  if (fechaMismatch) {
    warnings.push({
      code: 'SOURCE_LIMITATION',
      severity: 'warning',
      message:
        'La fecha codificada por el origen no coincide con la medianoche local del periodo; se usa Anyo + código de periodo.',
      scope: { seriesId },
    });
  }

  return {
    series: {
      seriesId,
      label,
      unit,
      scale,
      decimals,
      dimensions,
      observations,
    },
    warnings,
  };
}
