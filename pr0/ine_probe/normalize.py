"""Normalización de una serie cruda del INE al contrato v0.

Soporta las dos formas observadas: FK_ (por defecto) y T3_ (`?tip=A`).
Nunca inventa: lo que no se sabe queda en `null` y se declara en `warnings`.
"""

from __future__ import annotations

from typing import Any

from . import codes
from .contract import ApiError, ErrorCode


def _dimensions(raw: dict[str, Any], table: dict[str, Any]) -> list[dict[str, Any]]:
    names = table.get("variableNames", {})
    out: list[dict[str, Any]] = []
    for item in raw.get("MetaData") or []:
        variable_id = str(item.get("FK_Variable"))
        out.append(
            {
                "variableId": variable_id,
                "variable": names.get(variable_id, f"var:{variable_id}"),
                "valueId": str(item.get("Id")),
                "value": (item.get("Nombre") or "").strip(),
            }
        )
    return out


def normalize_series(
    raw: dict[str, Any],
    table: dict[str, Any],
    units: dict[str, dict[str, Any]],
    scales: dict[str, float],
    series_meta: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if not isinstance(raw, dict) or not raw.get("COD"):
        raise ApiError(
            ErrorCode.SOURCE_SCHEMA_CHANGED, 502, "Serie sin identificador COD", retryable=False
        )

    series_id = raw["COD"]
    label = (raw.get("Nombre") or "").strip()
    warnings: list[dict[str, Any]] = []

    unit_id = raw.get("FK_Unidad", raw.get("T3_Unidad"))
    unit = units.get(str(unit_id)) if unit_id is not None else None
    if unit is None:
        warnings.append(
            {
                "code": "UNIT_UNKNOWN",
                "severity": "warning",
                "message": f"Unidad desconocida (id={unit_id!r})",
                "scope": {"seriesId": series_id},
            }
        )

    scale_id = raw.get("FK_Escala", raw.get("T3_Escala"))
    scale = scales.get(str(scale_id), 1.0) if scale_id is not None else 1.0

    decimals = codes.decimals_from_series_meta(series_meta)

    dimensions = _dimensions(raw, table)
    if not dimensions:
        warnings.append(
            {
                "code": "DIMENSION_UNRESOLVED",
                "severity": "info",
                "message": (
                    "La respuesta no incluye MetaData; las dimensiones no se pueden "
                    "declarar (usar ?tip=M)."
                ),
                "scope": {"seriesId": series_id},
            }
        )

    observations: list[dict[str, Any]] = []
    fecha_mismatch = False
    for item in raw.get("Data") or []:
        if not isinstance(item, dict):
            raise ApiError(
                ErrorCode.SOURCE_SCHEMA_CHANGED, 502, "Observación no es objeto", retryable=False
            )
        period = codes.period_from_observation(item)

        if not fecha_mismatch and "Fecha" in item:
            if not codes.fecha_matches_period(item["Fecha"], period["year"], int(period["code"])):
                fecha_mismatch = True

        if item.get("Secreto") is True:
            status, value = "suppressed", None
        elif item.get("Valor") is None:
            status, value = "missing", None
        else:
            status, value = "observed", item["Valor"]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ApiError(
                    ErrorCode.SOURCE_SCHEMA_CHANGED,
                    502,
                    f"Valor no numérico en {series_id} {period['label']}",
                    retryable=False,
                )

        observations.append(
            {"period": period, "value": value, "status": status}
        )

    observations.sort(key=lambda o: (o["period"]["year"], int(o["period"]["code"])))
    _assert_no_duplicate_periods(observations, series_id)

    if fecha_mismatch:
        warnings.append(
            {
                "code": "SOURCE_LIMITATION",
                "severity": "warning",
                "message": (
                    "La fecha codificada por el origen no coincide con la medianoche "
                    "local del periodo; se usa Anyo + código de periodo."
                ),
                "scope": {"seriesId": series_id},
            }
        )

    series = {
        "seriesId": series_id,
        "label": label,
        "unit": unit,
        "scale": scale,
        "decimals": decimals,
        "dimensions": dimensions,
        "observations": observations,
    }
    return series, warnings


def _assert_no_duplicate_periods(observations: list[dict[str, Any]], series_id: str) -> None:
    seen: set[tuple[int, int]] = set()
    for obs in observations:
        key = (obs["period"]["year"], int(obs["period"]["code"]))
        if key in seen:
            raise ApiError(
                ErrorCode.SOURCE_SCHEMA_CHANGED,
                502,
                f"Periodo duplicado en {series_id}: {key}",
                retryable=False,
            )
        seen.add(key)
