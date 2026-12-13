"""Adaptador INE: implementa el contrato de adaptador (§7) sobre el cliente HTTP."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Callable

from . import catalog, codes, settings
from .contract import (
    ApiError,
    ErrorCode,
    dataset_version,
    query_hash,
    validate_query_spec,
    validate_result,
)
from .normalize import normalize_series

Clock = Callable[[], datetime]


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class IneAdapter:
    def __init__(
        self,
        client: Any,
        *,
        clock: Clock | None = None,
        max_rows: int = settings.MAX_ROWS,
    ) -> None:
        self.client = client
        self.clock = clock or _utc_now
        self.max_rows = max_rows
        self._units: dict[str, dict[str, Any]] | None = None
        self._scales: dict[str, float] | None = None
        self._series_meta: dict[str, dict[str, dict[str, Any]]] = {}
        self._series_meta_warnings: dict[str, list[dict[str, Any]]] = {}

    # -- catálogo -----------------------------------------------------------

    def describe(self) -> dict[str, Any]:
        return dict(catalog.SOURCE)

    def get_table(self, table_id: str) -> dict[str, Any]:
        try:
            return dict(catalog.get_table(table_id))
        except KeyError as exc:
            raise ApiError(ErrorCode.NOT_FOUND, 404, str(exc), retryable=False) from exc

    # -- consulta -----------------------------------------------------------

    def query(self, spec: dict[str, Any]) -> dict[str, Any]:
        spec = validate_query_spec(spec, catalog.known_table_ids())
        table = self.get_table(spec["tableId"])
        retrieved_at = self.clock()

        units = self._load_units()
        scales = self._load_scales()
        series_meta, meta_warnings = self._table_series_metadata(spec["tableId"])

        responses, failures = self._fetch_series(spec["series"])

        warnings: list[dict[str, Any]] = []
        warnings.extend(meta_warnings)
        license_info = catalog.SOURCE["license"]
        if license_info.get("id") in (None, "unknown"):
            warnings.append(
                {
                    "code": "NOT_PUBLISHABLE",
                    "severity": "blocking",
                    "message": (
                        "Licencia de la fuente sin verificar: no publicar la cita hasta "
                        "confirmar condiciones de reutilización."
                    ),
                }
            )
        for limitation in table.get("limitations", []):
            warnings.append(dict(limitation))

        series_results: list[dict[str, Any]] = []
        bodies: list[bytes] = []
        for series_id in spec["series"]:
            failure = failures.get(series_id)
            if failure is not None:
                warnings.append(
                    {
                        "code": "SERIES_UNAVAILABLE",
                        "severity": "warning",
                        "message": f"No se pudo obtener la serie {series_id}: {failure.detail}",
                        "scope": {"seriesId": series_id},
                    }
                )
                continue
            response = responses[series_id]
            bodies.append(response.body)
            series, series_warnings = normalize_series(
                response.json(),
                table,
                units,
                scales,
                series_meta.get(series_id),
            )
            series_results.append(series)
            warnings.extend(series_warnings)

        if not series_results:
            first_failure = next(iter(failures.values()), None)
            if first_failure is not None:
                raise first_failure
            raise ApiError(ErrorCode.SOURCE_UNAVAILABLE, 502, "Sin datos de origen")

        if spec.get("from") or spec.get("to"):
            series_results = _filter_by_dates(series_results, spec.get("from"), spec.get("to"))

        rows = sum(len(series["observations"]) for series in series_results)
        if rows > self.max_rows:
            raise ApiError(
                ErrorCode.RESULT_TOO_LARGE,
                413,
                f"{rows} filas superan el máximo de {self.max_rows}; acota el rango o las series",
                retryable=False,
            )

        if failures:
            status = "partial"
        elif rows == 0:
            status = "empty"
        else:
            status = "complete"

        attribution = {
            "licenseId": license_info["id"],
            "licenseName": license_info["name"],
            "licenseUrl": license_info["url"],
            "text": catalog.attribution_text(table, retrieved_at),
            "required": bool(license_info.get("attributionRequired", True)),
        }

        result = {
            "contract": settings.CONTRACT_VERSION,
            "queryHash": query_hash(spec),
            "status": status,
            "source": {
                "id": catalog.SOURCE["id"],
                "name": catalog.SOURCE["name"],
                "url": catalog.SOURCE["homepage"],
            },
            "table": {
                "id": spec["tableId"],
                "title": table["title"],
                "operationId": table["operationId"],
            },
            "series": series_results,
            "warnings": _dedupe_warnings(warnings),
            "provenance": {
                "sourceId": catalog.SOURCE["id"],
                "tableId": spec["tableId"],
                "seriesIds": list(spec["series"]),
                "sourceUrl": table["sourceUrl"],
                "retrievedAt": _iso(retrieved_at),
                "adapterVersion": settings.ADAPTER_VERSION,
                "datasetVersion": dataset_version(bodies),
            },
            "citation": _citation(table, retrieved_at),
            "attribution": attribution,
            "cache": {"hit": False, "ageSeconds": 0, "ttlSeconds": _ttl(table["periodicity"])},
            "limits": {"rowsReturned": rows, "rowsAvailable": rows, "truncated": False},
        }
        validate_result(result)
        return result

    # -- carga de metadatos -------------------------------------------------

    def _load_units(self) -> dict[str, dict[str, Any]]:
        if self._units is None:
            payload = self.client.get("UNIDADES").json()
            if not isinstance(payload, list):
                raise ApiError(
                    ErrorCode.SOURCE_SCHEMA_CHANGED, 502, "UNIDADES no es una lista", retryable=False
                )
            self._units = codes.parse_units(payload)
        return self._units

    def _load_scales(self) -> dict[str, float]:
        if self._scales is None:
            payload = self.client.get("ESCALAS").json()
            if not isinstance(payload, list):
                raise ApiError(
                    ErrorCode.SOURCE_SCHEMA_CHANGED, 502, "ESCALAS no es una lista", retryable=False
                )
            self._scales = codes.parse_scales(payload)
        return self._scales

    def _table_series_metadata(
        self, table_id: str
    ) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
        if table_id in self._series_meta:
            return self._series_meta[table_id], self._series_meta_warnings.get(table_id, [])
        try:
            payload = self.client.get(f"SERIES_TABLA/{table_id}").json()
            if not isinstance(payload, list):
                raise ValueError("SERIES_TABLA no es una lista")
            mapping = {item["COD"]: item for item in payload if isinstance(item, dict) and item.get("COD")}
            warnings: list[dict[str, Any]] = []
        except (ApiError, ValueError, KeyError) as exc:
            if isinstance(exc, ApiError) and exc.code is ErrorCode.INTERNAL:
                raise
            mapping = {}
            warnings = [
                {
                    "code": "SOURCE_LIMITATION",
                    "severity": "info",
                    "message": (
                        "Metadatos de serie no disponibles; decimales y atributos "
                        "opcionales quedan sin declarar."
                    ),
                }
            ]
        self._series_meta[table_id] = mapping
        self._series_meta_warnings[table_id] = warnings
        return mapping, warnings

    def _fetch_series(
        self, series_ids: list[str]
    ) -> tuple[dict[str, Any], dict[str, ApiError]]:
        responses: dict[str, Any] = {}
        failures: dict[str, ApiError] = {}
        paths = {
            series_id: f"DATOS_SERIE/{series_id}?nult=100000&tip=M"
            for series_id in series_ids
        }
        workers = max(1, min(settings.CONCURRENCY, len(paths)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(self.client.get, path): series_id for series_id, path in paths.items()}
            for future in as_completed(futures):
                series_id = futures[future]
                try:
                    responses[series_id] = future.result()
                except ApiError as exc:
                    failures[series_id] = exc
        return responses, failures


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def _filter_by_dates(
    series_results: list[dict[str, Any]], from_date: str | None, to_date: str | None
) -> list[dict[str, Any]]:
    for series in series_results:
        kept = []
        for obs in series["observations"]:
            start = obs["period"]["start"]
            if from_date and start < from_date:
                continue
            if to_date and start > to_date:
                continue
            kept.append(obs)
        series["observations"] = kept
    return [series for series in series_results if series["observations"]]


def _dedupe_warnings(warnings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[Any, ...]] = set()
    out: list[dict[str, Any]] = []
    for warning in warnings:
        key = (
            warning.get("code"),
            warning.get("message"),
            (warning.get("scope") or {}).get("seriesId"),
        )
        if key in seen:
            continue
        seen.add(key)
        out.append(warning)
    return out


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _ttl(periodicity: str) -> int:
    return int(settings.CACHE_TTL_S.get(periodicity, 86_400))


def _citation(table: dict[str, Any], retrieved_at: datetime) -> dict[str, str]:
    day = retrieved_at.date().isoformat()
    return {
        "plain": f"{catalog.SOURCE['name']}. {table['title']}. Tabla {table['tableId']}. "
        f"Consultado el {day}.",
        "url": table["sourceUrl"],
        "sourceUrl": table["sourceUrl"],
        "accessedAt": _iso(retrieved_at),
    }
