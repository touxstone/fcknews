"""Tests de contrato sobre las respuestas grabadas (C1–C3, C5, C15–C17)."""

from __future__ import annotations

import json
import unittest

from ine_probe.adapter import IneAdapter
from ine_probe.client import FixtureClient
from ine_probe.contract import ApiError, ErrorCode, query_hash, validate_result

from tests import support

FIXTURES = support.FIXTURES


class RecordingClient:
    """Envuelve un cliente y registra las rutas pedidas."""

    def __init__(self, inner):
        self.inner = inner
        self.paths: list[str] = []

    def get(self, path):
        self.paths.append(path)
        return self.inner.get(path)


class SelectivelyFailingClient:
    def __init__(self, inner, failing: set[str]):
        self.inner = inner
        self.failing = failing

    def get(self, path):
        for series_id in self.failing:
            if f"DATOS_SERIE/{series_id}?" in path:
                raise ApiError(ErrorCode.NOT_FOUND, 404, f"serie no encontrada: {series_id}")
        return self.inner.get(path)


class FixtureContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = FixtureClient(support.MANIFEST)
        cls.adapter = IneAdapter(cls.client, clock=support.recorded_at)

    def _golden_query(self, name: str, table: str, series: list[str]) -> dict:
        result = self.adapter.query(support.spec(table, series))
        self.assertEqual(result, support.golden(name), f"golden distinto: {name}")
        return result

    def test_golden_f1(self) -> None:
        result = self._golden_query("f1_24077_nacional", "24077", ["IPC290751"])
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["limits"]["rowsReturned"], 298)

    def test_golden_f2(self) -> None:
        result = self._golden_query(
            "f2_24078_ccaa", "24078", ["IPC290751", "IPC293660", "IPC294108", "IPC294332"]
        )
        self.assertEqual(result["status"], "complete")
        self.assertEqual(len(result["series"]), 4)

    def test_golden_f3(self) -> None:
        result = self._golden_query(
            "f3_76141_provincias", "76141", ["IPC305800", "IPC305856", "IPC307256"]
        )
        self.assertEqual(result["status"], "complete")
        self.assertEqual(len(result["series"]), 3)

    def test_provenance_complete(self) -> None:
        result = self.adapter.query(support.spec("24077", ["IPC290751"]))
        validate_result(result)
        provenance = result["provenance"]
        self.assertEqual(provenance["sourceId"], "ine")
        self.assertEqual(provenance["tableId"], "24077")
        self.assertEqual(provenance["seriesIds"], ["IPC290751"])
        self.assertEqual(provenance["retrievedAt"], support.manifest()["recordedAt"])
        self.assertTrue(provenance["datasetVersion"])

    def test_units_and_decimals(self) -> None:
        result = self.adapter.query(support.spec("24077", ["IPC290751"]))
        series = result["series"][0]
        self.assertEqual(series["unit"], {"code": "133", "label": "Índice", "symbol": None})
        self.assertEqual(series["scale"], 1.0)
        self.assertEqual(series["decimals"], 3)

    def test_observations_are_ascending(self) -> None:
        result = self.adapter.query(support.spec("24077", ["IPC290751"]))
        starts = [obs["period"]["start"] for obs in result["series"][0]["observations"]]
        self.assertEqual(starts, sorted(starts))
        self.assertEqual(starts[0], "2002-01-01")
        self.assertEqual(starts[-1], "2026-10-01")

    def test_dimensions_native(self) -> None:
        result = self.adapter.query(
            support.spec("24078", ["IPC290751", "IPC293660"])
        )
        andalucia = next(s for s in result["series"] if s["seriesId"] == "IPC293660")
        self.assertEqual(
            andalucia["dimensions"],
            [
                {
                    "variableId": "70",
                    "variable": "Comunidades y Ciudades Autónomas",
                    "valueId": "8997",
                    "value": "Andalucía",
                },
                {
                    "variableId": "762",
                    "variable": "Grupo COICOP",
                    "valueId": "304092",
                    "value": "Índice general",
                },
                {
                    "variableId": "3",
                    "variable": "Tipo de dato",
                    "valueId": "83",
                    "value": "Índice",
                },
            ],
        )

    def test_license_is_cc_by_4_with_attribution(self) -> None:
        result = self.adapter.query(support.spec("24077", ["IPC290751"]))
        blocking = [w for w in result["warnings"] if w["severity"] == "blocking"]
        self.assertEqual(blocking, [])
        attribution = result["attribution"]
        self.assertEqual(attribution["licenseId"], "cc-by-4.0")
        self.assertEqual(
            attribution["licenseUrl"], "https://creativecommons.org/licenses/by/4.0/"
        )
        self.assertTrue(attribution["required"])
        self.assertIn("CC BY 4.0", attribution["text"])
        self.assertIn("Instituto Nacional de Estadística", attribution["text"])
        self.assertIn("no avala", attribution["text"])
        self.assertIn("10/12/2026", attribution["text"])

    def test_unknown_license_blocks_publication(self) -> None:
        from unittest.mock import patch

        from ine_probe import catalog

        with patch.dict(catalog.LICENSE, {"id": "unknown", "name": "sin verificar"}):
            result = self.adapter.query(support.spec("24077", ["IPC290751"]))
        blocking = [w for w in result["warnings"] if w["severity"] == "blocking"]
        self.assertEqual([w["code"] for w in blocking], ["NOT_PUBLISHABLE"])

    def test_coverage_limitation_declared(self) -> None:
        result = self.adapter.query(support.spec("24077", ["IPC290751"]))
        messages = " ".join(w["message"] for w in result["warnings"])
        self.assertIn("2002", messages)

    def test_series_shared_across_tables(self) -> None:
        lists = {
            table: {item["COD"] for item in support.raw(f"SERIES_TABLA/{table}")}
            for table in ("24077", "24078", "76141")
        }
        for table, codes in lists.items():
            self.assertIn("IPC290751", codes, f"IPC290751 no está en {table}")

    def test_t3_shape_is_equivalent(self) -> None:
        from ine_probe import codes
        from ine_probe.catalog import get_table
        from ine_probe.normalize import normalize_series

        raw_t3 = support.raw("DATOS_TABLA/24077?tip=A")[0]
        units = codes.parse_units(support.raw("UNIDADES"))
        scales = codes.parse_scales(support.raw("ESCALAS"))
        series, warnings = normalize_series(raw_t3, get_table("24077"), units, scales)
        expected = support.golden("f1_24077_nacional")["series"][0]["observations"]
        self.assertEqual(series["observations"], expected)
        self.assertEqual(series["dimensions"], [])
        self.assertIn("DIMENSION_UNRESOLVED", [w["code"] for w in warnings])

    def test_nult_quirk_is_documented_and_avoided(self) -> None:
        quirk = support.raw("DATOS_TABLA/24078?nult=1")
        self.assertTrue(all(item["Data"] == [] for item in quirk))

        recording = RecordingClient(FixtureClient(support.MANIFEST))
        adapter = IneAdapter(recording, clock=support.recorded_at)
        adapter.query(support.spec("24077", ["IPC290751"]))
        data_paths = [p for p in recording.paths if p.startswith("DATOS_SERIE/")]
        self.assertTrue(data_paths)
        for path in data_paths:
            self.assertIn("nult=100000", path)
            self.assertIn("tip=M", path)

    def test_partial_failure_is_visible(self) -> None:
        client = SelectivelyFailingClient(FixtureClient(support.MANIFEST), {"IPC294332"})
        adapter = IneAdapter(client, clock=support.recorded_at)
        result = adapter.query(
            support.spec("24078", ["IPC290751", "IPC293660", "IPC294108", "IPC294332"])
        )
        self.assertEqual(result["status"], "partial")
        self.assertEqual(len(result["series"]), 3)
        failures = [w for w in result["warnings"] if w["code"] == "SERIES_UNAVAILABLE"]
        self.assertEqual(len(failures), 1)
        self.assertEqual(failures[0]["scope"]["seriesId"], "IPC294332")

    def test_all_series_failing_raises(self) -> None:
        client = SelectivelyFailingClient(
            FixtureClient(support.MANIFEST), {"IPC290751", "IPC293660"}
        )
        adapter = IneAdapter(client, clock=support.recorded_at)
        with self.assertRaises(ApiError) as ctx:
            adapter.query(support.spec("24078", ["IPC290751", "IPC293660"]))
        self.assertEqual(ctx.exception.code, ErrorCode.NOT_FOUND)

    def test_reproducible(self) -> None:
        spec = support.spec("24078", ["IPC290751", "IPC293660"])
        first = self.adapter.query(spec)
        second = self.adapter.query(spec)
        self.assertEqual(first, second)

    def test_query_hash_ignores_series_order(self) -> None:
        first = self.adapter.query(support.spec("24078", ["IPC290751", "IPC293660"]))
        second = self.adapter.query(support.spec("24078", ["IPC293660", "IPC290751"]))
        self.assertEqual(first["queryHash"], second["queryHash"])
        self.assertEqual(
            query_hash(support.spec("24078", ["IPC290751", "IPC293660"])),
            first["queryHash"],
        )

    def test_date_filter(self) -> None:
        result = self.adapter.query(
            support.spec("24077", ["IPC290751"], **{"from": "2026-01-01"})
        )
        starts = [obs["period"]["start"] for obs in result["series"][0]["observations"]]
        self.assertTrue(all(start >= "2026-01-01" for start in starts))
        self.assertEqual(len(starts), 10)

    def test_empty_result_is_not_an_error(self) -> None:
        result = self.adapter.query(
            support.spec("24077", ["IPC290751"], **{"from": "2099-01-01"})
        )
        self.assertEqual(result["status"], "empty")
        self.assertEqual(result["series"], [])
        self.assertEqual(result["limits"]["rowsReturned"], 0)

    def test_row_limit(self) -> None:
        adapter = IneAdapter(FixtureClient(support.MANIFEST), clock=support.recorded_at, max_rows=10)
        with self.assertRaises(ApiError) as ctx:
            adapter.query(support.spec("24077", ["IPC290751"]))
        self.assertEqual(ctx.exception.code, ErrorCode.RESULT_TOO_LARGE)
        self.assertEqual(ctx.exception.status, 413)

    def test_invalid_contract_version(self) -> None:
        bad = support.spec("24077", ["IPC290751"], contract="9.9")
        with self.assertRaises(ApiError) as ctx:
            self.adapter.query(bad)
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_QUERY)

    def test_series_limit(self) -> None:
        bad = support.spec("76141", [f"X{i}" for i in range(51)])
        with self.assertRaises(ApiError) as ctx:
            self.adapter.query(bad)
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_QUERY)


if __name__ == "__main__":
    unittest.main()
