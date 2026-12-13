"""Guardas del camino con IA (contrato §6.7 y §1.3.5).

- El digesto es lo único que el modelo puede ver del catálogo.
- La guarda numérica impide que una explicación introduzca cifras ajenas.
"""

from __future__ import annotations

import math
import re
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable

from . import settings

#: Heurística conservadora de tokenización para español/JSON.
#: En CI debe sustituirse por el tokenizer real del modelo elegido (C11).
CHARS_PER_TOKEN = 3.5


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text) / CHARS_PER_TOKEN)


def build_digest(
    candidates: Iterable[dict[str, Any]],
    max_candidates: int = settings.AI_MAX_CANDIDATES,
) -> dict[str, Any]:
    """Construye la representación compacta y determinista que ve el modelo.

    Nunca incluye observaciones: solo identificadores y metadatos acotados.
    """
    selected = list(candidates)[:max_candidates]
    lines = ["serie|tabla|etiqueta|unidad|periodicidad|cobertura"]
    for candidate in selected:
        label = (candidate.get("label") or "")[:90]
        unit = candidate.get("unit") or "?"
        coverage = candidate.get("coverage") or ""
        lines.append(
            "|".join(
                [
                    str(candidate.get("seriesId", "")),
                    str(candidate.get("tableId", "")),
                    label,
                    str(unit),
                    str(candidate.get("periodicity", "")),
                    str(coverage),
                ]
            )
        )
    text = "\n".join(lines)
    return {"text": text, "tokens": estimate_tokens(text), "count": len(selected)}


# ---------------------------------------------------------------------------
# Guarda numérica
# ---------------------------------------------------------------------------

_NUMBER_RE = re.compile(r"(?<![\w.,])-?\d+(?:[.,]\d+)*(?![\w])")


def _interpretations(raw: str) -> set[str]:
    """Interpretaciones plausibles de un número (es/en) en forma canónica."""
    negative = raw.startswith("-")
    body = raw.lstrip("+-")
    out: set[str] = set()

    if "," in body and "." in body:
        # 1.234,56 -> 1234.56
        out.add(body.replace(".", "").replace(",", "."))
    elif "," in body:
        # 3,4 -> 3.4
        out.add(body.replace(",", "."))
    elif "." in body:
        parts = body.split(".")
        out.add(body)  # 105.651 como decimal
        if len(parts) > 1 and all(len(part) == 3 for part in parts[1:]):
            out.add("".join(parts))  # 1.234 como miles
    else:
        out.add(body)

    canonical: set[str] = set()
    for candidate in out:
        try:
            value = Decimal(candidate).normalize()
        except InvalidOperation:
            continue
        text = format(value, "f")
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        if negative and text != "0":
            text = "-" + text
        canonical.add(text)
    return canonical


def normalize_number(raw: str) -> str:
    interpretations = _interpretations(raw)
    if len(interpretations) != 1:
        # Ambiguo: se devuelve la interpretación decimal, la más habitual en la app.
        return _canonical_decimal(raw)
    return next(iter(interpretations))


def _canonical_decimal(raw: str) -> str:
    try:
        value = Decimal(raw.replace(".", "").replace(",", ".")).normalize()
        text = format(value, "f")
        return text.rstrip("0").rstrip(".") if "." in text else text
    except InvalidOperation:
        return raw


def collect_allowed_numbers(result: dict[str, Any]) -> set[str]:
    """Valores observados y años del resultado, en forma canónica."""
    allowed: set[str] = set()
    for series in result.get("series", []):
        decimals = series.get("decimals")
        for obs in series.get("observations", []):
            value = obs.get("value")
            if value is None:
                continue
            if isinstance(decimals, int):
                allowed |= _interpretations(f"{value:.{decimals}f}")
            allowed |= _interpretations(repr(value))
            allowed.add(normalize_number(str(value)))
            period = obs.get("period") or {}
            if "year" in period:
                allowed.add(normalize_number(str(period["year"])))
    return allowed


def foreign_numbers(text: str, allowed: set[str]) -> list[str]:
    """Números del texto que no corresponden a ningún dato del resultado."""
    foreign: list[str] = []
    for match in _NUMBER_RE.finditer(text):
        raw = match.group(0)
        interpretations = _interpretations(raw)
        if not interpretations:
            continue
        if interpretations & allowed:
            continue
        foreign.append(raw)
    return foreign
