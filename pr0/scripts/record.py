#!/usr/bin/env python3
"""Graba las respuestas de la API del INE usadas por PR 0.

Uso:
    cd pr0 && python3 scripts/record.py

Requiere red. Escribe `fixtures/raw/*.json` y `fixtures/manifest.json`.
Los tests no usan red: leen estas respuestas.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ine_probe.client import HttpClient  # noqa: E402
from ine_probe.contract import ApiError  # noqa: E402

RAW = ROOT / "fixtures" / "raw"

#: Series del piloto. F2: IPC por CCAA; F3: IPC provincial.
SERIES_F2 = ["IPC290751", "IPC293660", "IPC294108", "IPC294332"]
SERIES_F3 = ["IPC305800", "IPC305856", "IPC307256"]


def safe_name(path: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", path).strip("_")[:140] + ".json"


def build_requests() -> list[tuple[str, str]]:
    requests: list[tuple[str, str]] = [
        ("UNIDADES", "UNIDADES"),
        ("ESCALAS", "ESCALAS"),
        ("TABLAS_OPERACION/IPC?det=2", "TABLAS_OPERACION/IPC?det=2"),
        ("SERIES_TABLA/24077", "SERIES_TABLA/24077"),
        ("SERIES_TABLA/24078", "SERIES_TABLA/24078"),
        ("SERIES_TABLA/76141", "SERIES_TABLA/76141"),
        ("DATOS_TABLA/24077", "DATOS_TABLA/24077"),
        ("DATOS_TABLA/24077?tip=A", "DATOS_TABLA/24077?tip=A"),
        ("DATOS_TABLA/24078?nult=1", "DATOS_TABLA/24078?nult=1"),
    ]
    for series_id in SERIES_F2 + SERIES_F3:
        path = f"DATOS_SERIE/{series_id}?nult=100000&tip=M"
        requests.append((path, path))
    return requests


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    client = HttpClient()
    recorded_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    entries: dict[str, dict[str, object]] = {}

    for key, path in build_requests():
        try:
            response = client.get(path)
        except ApiError as exc:
            print(f"ERROR {path}: {exc}", file=sys.stderr)
            return 1
        if response.status != 200 or not response.body.lstrip().startswith((b"[", b"{")):
            print(f"ERROR {path}: estado {response.status}", file=sys.stderr)
            return 1

        filename = safe_name(key)
        (RAW / filename).write_bytes(response.body)
        entries[path] = {
            "request": path,
            "file": f"raw/{filename}",
            "status": response.status,
            "finalUrl": response.url,
            "redirects": response.redirects,
            "contentType": response.content_type,
            "bytes": len(response.body),
            "sha256": hashlib.sha256(response.body).hexdigest(),
        }
        print(f"ok {path} -> {filename} ({len(response.body)} bytes, {response.redirects} redirecciones)")

    manifest = {
        "recordedAt": recorded_at,
        "baseUrl": client.base_url,
        "entries": entries,
    }
    (ROOT / "fixtures" / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n{len(entries)} respuestas grabadas en {RAW}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
