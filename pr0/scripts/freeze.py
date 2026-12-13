#!/usr/bin/env python3
"""Congela los golden files del contrato a partir de las respuestas grabadas.

Uso:
    cd pr0 && python3 scripts/freeze.py
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ine_probe.adapter import IneAdapter  # noqa: E402
from ine_probe.client import FixtureClient  # noqa: E402

FIXTURES = ROOT / "fixtures"

SPECS = {
    "f1_24077_nacional": {
        "contract": "0.1",
        "sourceId": "ine",
        "tableId": "24077",
        "series": ["IPC290751"],
        "format": "long",
        "includeSuppressed": False,
    },
    "f2_24078_ccaa": {
        "contract": "0.1",
        "sourceId": "ine",
        "tableId": "24078",
        "series": ["IPC290751", "IPC293660", "IPC294108", "IPC294332"],
        "format": "long",
        "includeSuppressed": False,
    },
    "f3_76141_provincias": {
        "contract": "0.1",
        "sourceId": "ine",
        "tableId": "76141",
        "series": ["IPC305800", "IPC305856", "IPC307256"],
        "format": "long",
        "includeSuppressed": False,
    },
}


def main() -> int:
    manifest_path = FIXTURES / "manifest.json"
    client = FixtureClient(manifest_path)
    recorded = datetime.fromisoformat(client.recorded_at.replace("Z", "+00:00"))
    adapter = IneAdapter(client, clock=lambda: recorded)

    out_dir = FIXTURES / "golden"
    out_dir.mkdir(parents=True, exist_ok=True)

    for name, spec in SPECS.items():
        result = adapter.query(spec)
        path = out_dir / f"{name}.json"
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        rows = result["limits"]["rowsReturned"]
        print(f"{name}: {len(result['series'])} series, {rows} filas -> {path.name}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
