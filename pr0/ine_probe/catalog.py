"""Catálogo curado de PR 0.

No es el catálogo definitivo: son las tres tablas del piloto, con los metadatos
mínimos que el contrato exige. La licencia queda como `unknown` a propósito:
publicar sin verificarla debe bloquear la cita (C17).
"""

from __future__ import annotations

from typing import Any

from . import settings

LICENSE: dict[str, Any] = {
    "id": "cc-by-4.0",
    "name": "Creative Commons Attribution 4.0 International",
    "url": "https://creativecommons.org/licenses/by/4.0/",
    "attributionRequired": True,
    "redistributionAllowed": True,
    "checkedAt": "2026-12-10",
    "notes": (
        "Licencia confirmada por el equipo el 2026-12-10 (Aviso Legal del INE). "
        "La atribución es obligatoria; el INE no avala ni es responsable del "
        "análisis derivado."
    ),
}

ATTRIBUTION_TEMPLATE = (
    "Fuente: Instituto Nacional de Estadística (INE) — {operation}. "
    "Datos extraídos el {date} y reutilizados bajo licencia CC BY 4.0. "
    "El INE no avala ni es responsable del análisis derivado."
)


def attribution_text(table: dict[str, Any], accessed_at: Any) -> str:
    """Texto de atribución exigido por CC BY 4.0 y por el Aviso Legal del INE."""
    return ATTRIBUTION_TEMPLATE.format(
        operation=table.get("operationName", "operación estadística"),
        date=accessed_at.strftime("%d/%m/%Y"),
    )

SOURCE: dict[str, Any] = {
    "id": "ine",
    "name": "Instituto Nacional de Estadística",
    "homepage": "https://www.ine.es/",
    "license": LICENSE,
    "capabilities": {
        "catalogSearch": "curated",
        "dimensionFilter": "emulated",
        "timeRange": "emulated",
        "seriesMetadata": "native",
        "periodicitySupport": ["monthly"],
        "maxSeriesPerQuery": settings.MAX_SERIES_PER_QUERY,
        "bulkExport": True,
        "rateLimit": None,
    },
    "adapterVersion": settings.ADAPTER_VERSION,
    "health": "ok",
}


def _table(
    table_id: str,
    title: str,
    *,
    operation_name: str = "Índice de Precios de Consumo (IPC)",
    series_count: int | None,
    tags: list[str],
    variable_names: dict[str, str],
    limitations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "sourceId": "ine",
        "tableId": table_id,
        "operationId": "25",
        "operationName": operation_name,
        "title": title,
        "description": None,
        "periodicity": "monthly",
        "coverage": {"from": "2002-01-01"},
        "seriesCount": series_count,
        "sourceUrl": f"https://www.ine.es/jaxiT3/Datos.htm?t={table_id}",
        "tags": tags,
        "curation": {"level": "curated", "reviewedAt": "2026-12-10", "notes": None},
        "variables": [
            {"variableId": key, "name": name} for key, name in variable_names.items()
        ],
        "variableNames": variable_names,
        "measure": "index",
        "limitations": limitations or [],
    }


#: Limitación común a las tres tablas del IPC.
_IPC_COVERAGE = {
    "code": "SOURCE_LIMITATION",
    "severity": "warning",
    "message": (
        "La tabla se anuncia desde 1961, pero la serie servida por la API "
        "comienza en 2002-01 (cambio de base). No comparar con series anteriores "
        "sin comprobar el enlace."
    ),
}

TABLES: dict[str, dict[str, Any]] = {
    "24077": _table(
        "24077",
        "Índice general nacional. Series desde enero de 1961",
        series_count=1,
        tags=["ipc", "precios", "nacional"],
        variable_names={"349": "Total Nacional", "762": "Grupo COICOP", "3": "Tipo de dato"},
        limitations=[_IPC_COVERAGE],
    ),
    "24078": _table(
        "24078",
        "Índice general por comunidades autónomas. Series desde enero de 1978",
        series_count=20,
        tags=["ipc", "precios", "ccaa"],
        variable_names={
            "70": "Comunidades y Ciudades Autónomas",
            "349": "Total Nacional",
            "762": "Grupo COICOP",
            "3": "Tipo de dato",
        },
        limitations=[_IPC_COVERAGE],
    ),
    "76141": _table(
        "76141",
        "Índices provinciales: general y de grupos ECOICOP ver.2",
        series_count=2968,
        tags=["ipc", "precios", "provincias"],
        variable_names={
            "115": "Provincias",
            "762": "Grupo COICOP",
            "3": "Tipo de dato",
        },
        limitations=[
            _IPC_COVERAGE,
            {
                "code": "SOURCE_LIMITATION",
                "severity": "info",
                "message": (
                    "La tabla contiene 2.968 series; la consulta exige seleccionar "
                    "series explícitamente (máximo 50 por petición)."
                ),
            },
        ],
    ),
}


def known_table_ids() -> set[str]:
    return set(TABLES)


def get_table(table_id: str) -> dict[str, Any]:
    try:
        return TABLES[table_id]
    except KeyError as exc:
        raise KeyError(f"Tabla no registrada: {table_id}") from exc


def list_tables() -> list[dict[str, Any]]:
    return [TABLES[key] for key in sorted(TABLES)]
