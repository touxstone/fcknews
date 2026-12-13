"""Traducción de códigos del origen a valores del contrato.

Todo lo que aquí se asume está verificado en `reports/pr0-findings.md`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from .contract import ApiError, ErrorCode

MADRID = ZoneInfo("Europe/Madrid")


def parse_units(payload: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """`/UNIDADES` -> {id: UnitRef}."""
    units: dict[str, dict[str, Any]] = {}
    for item in payload:
        unit_id = str(item["Id"])
        units[unit_id] = {
            "code": unit_id,
            "label": (item.get("Nombre") or "").strip(),
            "symbol": (item.get("Abrev") or None),
        }
    return units


def parse_scales(payload: list[dict[str, Any]]) -> dict[str, float]:
    """`/ESCALAS` -> {id: factor}. `Factor` llega como '1E3'."""
    scales: dict[str, float] = {}
    for item in payload:
        try:
            scales[str(item["Id"])] = float(item["Factor"])
        except (KeyError, TypeError, ValueError):
            continue
    return scales


def _month_from_observation(obs: dict[str, Any]) -> int:
    if "FK_Periodo" in obs and obs["FK_Periodo"] is not None:
        code = obs["FK_Periodo"]
    elif "T3_Periodo" in obs and obs["T3_Periodo"] is not None:
        code = obs["T3_Periodo"]
    else:
        raise ApiError(
            ErrorCode.SOURCE_SCHEMA_CHANGED,
            502,
            "Observación sin código de periodo (FK_Periodo/T3_Periodo)",
            retryable=False,
        )

    if isinstance(code, int):
        month = code
    elif isinstance(code, str):
        # Formatos observados: 'M10', 'M09'. Otros prefijos no son mensuales.
        if not code.upper().startswith("M"):
            raise ApiError(
                ErrorCode.UNSUPPORTED_CAPABILITY,
                422,
                f"Periodicidad no soportada en v0 (mensual): {code!r}",
                retryable=False,
            )
        try:
            month = int(code[1:])
        except ValueError as exc:
            raise ApiError(
                ErrorCode.SOURCE_SCHEMA_CHANGED,
                502,
                f"Código de periodo ilegible: {code!r}",
                retryable=False,
            ) from exc
    else:
        raise ApiError(
            ErrorCode.SOURCE_SCHEMA_CHANGED,
            502,
            f"Tipo de periodo inesperado: {type(code).__name__}",
            retryable=False,
        )

    if not 1 <= month <= 12:
        raise ApiError(
            ErrorCode.SOURCE_SCHEMA_CHANGED,
            502,
            f"Mes fuera de rango: {month}",
            retryable=False,
        )
    return month


def period_from_observation(obs: dict[str, Any]) -> dict[str, Any]:
    """Construye `period` desde Anyo + código, no desde `Fecha` (ver hallazgo H9)."""
    year = obs.get("Anyo")
    if not isinstance(year, int):
        raise ApiError(
            ErrorCode.SOURCE_SCHEMA_CHANGED, 502, "Observación sin 'Anyo' entero", retryable=False
        )
    month = _month_from_observation(obs)
    return {
        "year": year,
        "code": str(month),
        "label": f"{year:04d}-{month:02d}",
        "start": f"{year:04d}-{month:02d}-01",
    }


def local_midnight_ms(year: int, month: int) -> int:
    """Medianoche local de Madrid en epoch ms (así codifica el INE sus fechas)."""
    return int(datetime(year, month, 1, tzinfo=MADRID).timestamp() * 1000)


def fecha_ms(value: Any) -> int | None:
    """Acepta epoch en ms (forma FK_) o ISO-8601 (forma T3_)."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        try:
            return int(datetime.fromisoformat(value).timestamp() * 1000)
        except ValueError:
            return None
    return None


def fecha_matches_period(value: Any, year: int, month: int, tolerance_ms: int = 3_600_000) -> bool:
    """Comprueba que `Fecha` cae en la medianoche local del periodo (±1 h por DST)."""
    got = fecha_ms(value)
    if got is None:
        return False
    return abs(got - local_midnight_ms(year, month)) <= tolerance_ms


def decimals_from_series_meta(meta: dict[str, Any] | None) -> int | None:
    if not meta:
        return None
    value = meta.get("Decimales")
    return int(value) if isinstance(value, int) else None


def shape_of(raw: dict[str, Any]) -> str:
    """'t3' si la respuesta usa el serializador T3_, 'fk' en caso contrario."""
    if "T3_Unidad" in raw or "T3_Escala" in raw:
        return "t3"
    return "fk"
