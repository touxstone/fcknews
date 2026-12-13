"""Utilidades compartidas por los tests de PR 0."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"
MANIFEST = FIXTURES / "manifest.json"


def manifest() -> dict[str, Any]:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def recorded_at() -> datetime:
    return datetime.fromisoformat(manifest()["recordedAt"].replace("Z", "+00:00"))


def raw(request: str) -> Any:
    entry = manifest()["entries"][request]
    return json.loads((FIXTURES / entry["file"]).read_text(encoding="utf-8"))


def golden(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / "golden" / f"{name}.json").read_text(encoding="utf-8"))


def spec(table: str, series: list[str], **extra: Any) -> dict[str, Any]:
    out = {
        "contract": "0.1",
        "sourceId": "ine",
        "tableId": table,
        "series": list(series),
        "format": "long",
        "includeSuppressed": False,
    }
    out.update(extra)
    return out
