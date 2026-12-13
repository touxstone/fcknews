"""Núcleo del contrato: errores, validación, hash y verificación de invariantes.

Sin dependencias externas. Este módulo es la referencia ejecutable del contrato
de arranque v0 (§4, §6.6, §12).
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from enum import Enum
from typing import Any, Iterable

from . import settings


class ErrorCode(str, Enum):
    INVALID_QUERY = "INVALID_QUERY"
    NOT_FOUND = "NOT_FOUND"
    UNSUPPORTED_CAPABILITY = "UNSUPPORTED_CAPABILITY"
    RESULT_TOO_LARGE = "RESULT_TOO_LARGE"
    SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"
    SOURCE_TIMEOUT = "SOURCE_TIMEOUT"
    SOURCE_RATE_LIMITED = "SOURCE_RATE_LIMITED"
    SOURCE_SCHEMA_CHANGED = "SOURCE_SCHEMA_CHANGED"
    PARTIAL_SOURCE_FAILURE = "PARTIAL_SOURCE_FAILURE"
    AI_BUDGET_EXCEEDED = "AI_BUDGET_EXCEEDED"
    AI_INVALID_OUTPUT = "AI_INVALID_OUTPUT"
    STALE_DATA_BLOCKED = "STALE_DATA_BLOCKED"
    INTERNAL = "INTERNAL"


#: Códigos en los que el adaptador puede reintentar (contrato §7, A2).
RETRYABLE = {
    ErrorCode.SOURCE_UNAVAILABLE,
    ErrorCode.SOURCE_TIMEOUT,
    ErrorCode.SOURCE_RATE_LIMITED,
}


class ApiError(Exception):
    """Error de dominio con la forma de `application/problem+json` (contrato §6.6)."""

    def __init__(
        self,
        code: ErrorCode,
        status: int,
        detail: str,
        *,
        retryable: bool | None = None,
        field_errors: list[dict[str, str]] | None = None,
        retry_after_seconds: int | None = None,
    ) -> None:
        self.code = ErrorCode(code)
        self.status = status
        self.detail = detail
        self.retryable = self.code in RETRYABLE if retryable is None else retryable
        self.field_errors = field_errors or []
        self.retry_after_seconds = retry_after_seconds
        super().__init__(f"{self.code.value}: {detail}")

    def to_problem(self) -> dict[str, Any]:
        problem: dict[str, Any] = {
            "type": f"https://example.invalid/problems/{self.code.value.lower()}",
            "title": self.code.value.replace("_", " ").title(),
            "status": self.status,
            "code": self.code.value,
            "detail": self.detail,
            "retryable": self.retryable,
        }
        if self.field_errors:
            problem["fieldErrors"] = self.field_errors
        if self.retry_after_seconds is not None:
            problem["retryAfterSeconds"] = self.retry_after_seconds
        return problem


def origin_status_to_code(status: int) -> ErrorCode:
    """Traduce un estado HTTP del origen a un código del contrato."""
    if status == 404:
        return ErrorCode.NOT_FOUND
    if status == 400:
        return ErrorCode.INVALID_QUERY
    if status == 429:
        return ErrorCode.SOURCE_RATE_LIMITED
    if 500 <= status <= 599:
        return ErrorCode.SOURCE_UNAVAILABLE
    return ErrorCode.SOURCE_UNAVAILABLE


# ---------------------------------------------------------------------------
# Serialización canónica y hash de consulta
# ---------------------------------------------------------------------------

def canonical_json(value: Any) -> str:
    """JSON canónico: claves ordenadas, sin espacios, UTF-8 sin escapar."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def canonical_spec(spec: dict[str, Any]) -> dict[str, Any]:
    """Normaliza el QuerySpec para que el hash no dependa del orden de series."""
    out = dict(spec)
    out["series"] = sorted(out.get("series", []))
    return out


def query_hash(spec: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(canonical_spec(spec)).encode("utf-8")).hexdigest()


def dataset_version(bodies: Iterable[bytes]) -> str:
    """Huella del conjunto de respuestas crudas usadas (trazabilidad, no identidad)."""
    h = hashlib.sha256()
    for body in bodies:
        h.update(len(body).to_bytes(8, "big"))
        h.update(body)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Validación del QuerySpec
# ---------------------------------------------------------------------------

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _is_date(value: str) -> bool:
    if not isinstance(value, str) or not _DATE_RE.match(value):
        return False
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def validate_query_spec(spec: dict[str, Any], known_tables: set[str]) -> dict[str, Any]:
    """Valida y devuelve el spec normalizado. Lanza ApiError INVALID_QUERY."""
    errors: list[dict[str, str]] = []

    def bad(field: str, message: str) -> None:
        errors.append({"field": field, "code": "invalid", "message": message})

    if not isinstance(spec, dict):
        raise ApiError(ErrorCode.INVALID_QUERY, 400, "El cuerpo no es un objeto JSON")

    if spec.get("contract") != settings.CONTRACT_VERSION:
        bad("contract", f"Se esperaba '{settings.CONTRACT_VERSION}'")

    source_id = spec.get("sourceId")
    if not isinstance(source_id, str) or not source_id:
        bad("sourceId", "Obligatorio")

    table_id = spec.get("tableId")
    if not isinstance(table_id, str) or not table_id:
        bad("tableId", "Obligatorio")
    elif table_id not in known_tables:
        bad("tableId", f"Tabla no registrada en el catálogo: {table_id}")

    series = spec.get("series")
    if not isinstance(series, list) or not series:
        bad("series", "Debe ser una lista no vacía")
    else:
        if len(series) > settings.MAX_SERIES_PER_QUERY:
            bad("series", f"Máximo {settings.MAX_SERIES_PER_QUERY} series por consulta")
        if any(not isinstance(s, str) or not s for s in series):
            bad("series", "Todos los identificadores deben ser cadenas no vacías")
        if len(set(series)) != len(series):
            bad("series", "Series duplicadas")

    for field in ("from", "to"):
        value = spec.get(field)
        if value is not None and not _is_date(value):
            bad(field, "Formato esperado YYYY-MM-DD")

    if _is_date(spec.get("from", "")) and _is_date(spec.get("to", "")):
        if spec["from"] > spec["to"]:
            bad("from", "No puede ser posterior a 'to'")

    if spec.get("format") != "long":
        bad("format", "v0 solo admite 'long'")

    if spec.get("includeSuppressed") is not False:
        bad("includeSuppressed", "v0 exige false")

    if errors:
        raise ApiError(
            ErrorCode.INVALID_QUERY,
            400,
            "Parámetros de consulta inválidos",
            field_errors=errors,
        )

    normalized = {
        "contract": settings.CONTRACT_VERSION,
        "sourceId": source_id,
        "tableId": table_id,
        "series": list(series),
        "format": "long",
        "includeSuppressed": False,
    }
    for field in ("from", "to"):
        if spec.get(field) is not None:
            normalized[field] = spec[field]
    return normalized


# ---------------------------------------------------------------------------
# Verificación de invariantes del ResultSet
# ---------------------------------------------------------------------------

_OBS_STATUS = {"observed", "suppressed", "missing", "notApplicable"}
_WARNING_SEVERITY = {"info", "warning", "blocking"}
_WARNING_CODES = {
    "UNIT_UNKNOWN",
    "DIMENSION_UNRESOLVED",
    "COMPARABILITY_BREAK",
    "STALE_DATA",
    "PARTIAL_COVERAGE",
    "SOURCE_LIMITATION",
    "SERIES_UNAVAILABLE",
    "NOT_PUBLISHABLE",
}


def validate_result(result: dict[str, Any]) -> None:
    """Comprueba I1–I3, I9–I11 y la forma del ResultSet. Lanza ValueError."""
    required = {"contract", "queryHash", "status", "source", "table", "series",
                "warnings", "provenance", "citation", "attribution", "limits"}
    missing = required - set(result)
    if missing:
        raise ValueError(f"ResultSet incompleto: faltan {sorted(missing)}")

    if result["contract"] != settings.CONTRACT_VERSION:
        raise ValueError("contract incorrecto en ResultSet")
    if result["status"] not in {"complete", "partial", "truncated", "empty"}:
        raise ValueError(f"status inválido: {result['status']}")

    provenance = result["provenance"]
    for key in ("sourceId", "tableId", "seriesIds", "sourceUrl", "retrievedAt", "adapterVersion"):
        if not provenance.get(key):
            raise ValueError(f"provenance.{key} vacío (I2)")
    if not provenance["seriesIds"]:
        raise ValueError("provenance.seriesIds vacío (I2)")

    citation = result["citation"]
    if not citation.get("plain") or not citation.get("url") or not citation.get("accessedAt"):
        raise ValueError("citation incompleta")

    attribution = result["attribution"]
    for key in ("licenseId", "licenseName", "licenseUrl", "text"):
        if not attribution.get(key):
            raise ValueError(f"attribution.{key} vacío (I11)")
    if not isinstance(attribution.get("required"), bool):
        raise ValueError("attribution.required debe ser booleano")

    for warning in result["warnings"]:
        if warning.get("code") not in _WARNING_CODES:
            raise ValueError(f"warning code inválido: {warning.get('code')}")
        if warning.get("severity") not in _WARNING_SEVERITY:
            raise ValueError(f"warning severity inválida: {warning.get('severity')}")

    for series in result["series"]:
        if not series.get("seriesId"):
            raise ValueError("seriesId vacío")
        if series.get("unit") is not None and not series["unit"].get("code"):
            raise ValueError("unit sin code")
        if not isinstance(series.get("scale"), (int, float)):
            raise ValueError("scale no numérica")
        if not isinstance(series.get("observations"), list):
            raise ValueError("observations no es lista")
        for obs in series["observations"]:
            if obs.get("status") not in _OBS_STATUS:
                raise ValueError(f"observation.status inválido: {obs.get('status')}")
            if obs["status"] == "observed" and not isinstance(obs.get("value"), (int, float)):
                raise ValueError("observation observada sin valor numérico (I10)")
            if obs["status"] in {"suppressed", "missing"} and obs.get("value") is not None:
                raise ValueError("observation no observada con valor (I10)")
            period = obs.get("period") or {}
            for key in ("year", "code", "label", "start"):
                if key not in period:
                    raise ValueError(f"period sin '{key}'")
