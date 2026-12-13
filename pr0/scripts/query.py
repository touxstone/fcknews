#!/usr/bin/env python3
"""CLI mínima de PR 0: ejecuta una consulta contra fixtures o contra la API.

Uso:
    cd pr0 && python3 scripts/query.py --table 24077 --series IPC290751
    cd pr0 && python3 scripts/query.py --table 24078 --series IPC290751 IPC293660 --from 2025-01-01
    cd pr0 && python3 scripts/query.py --table 24077 --series IPC290751 --live --json
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ine_probe.adapter import IneAdapter  # noqa: E402
from ine_probe.client import FixtureClient, HttpClient  # noqa: E402

FIXTURES = ROOT / "fixtures"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Consulta de referencia PR 0")
    parser.add_argument("--table", required=True)
    parser.add_argument("--series", nargs="+", required=True)
    parser.add_argument("--from", dest="from_date")
    parser.add_argument("--to", dest="to_date")
    parser.add_argument("--live", action="store_true", help="consultar la API real")
    parser.add_argument("--json", action="store_true", help="imprimir el ResultSet completo")
    parser.add_argument("--out", help="guardar el ResultSet en un fichero")
    args = parser.parse_args(argv)

    if args.live:
        adapter = IneAdapter(HttpClient(), clock=lambda: datetime.now(timezone.utc))
    else:
        client = FixtureClient(FIXTURES / "manifest.json")
        recorded = datetime.fromisoformat(client.recorded_at.replace("Z", "+00:00"))
        adapter = IneAdapter(client, clock=lambda: recorded)

    spec = {
        "contract": "0.1",
        "sourceId": "ine",
        "tableId": args.table,
        "series": args.series,
        "format": "long",
        "includeSuppressed": False,
    }
    if args.from_date:
        spec["from"] = args.from_date
    if args.to_date:
        spec["to"] = args.to_date

    result = adapter.query(spec)

    if args.out:
        Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    print(f"estado        : {result['status']}")
    print(f"series        : {len(result['series'])}")
    print(f"filas         : {result['limits']['rowsReturned']}")
    print(f"hash          : {result['queryHash'][:16]}…")
    print(f"consultado    : {result['provenance']['retrievedAt']}")
    print(f"dataset       : {result['provenance']['datasetVersion'][:16]}…")
    print("cita          :", result["citation"]["plain"])
    warnings = result["warnings"]
    print(f"avisos        : {len(warnings)}")
    for warning in warnings:
        print(f"  - [{warning['severity']}] {warning['code']}: {warning['message']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
