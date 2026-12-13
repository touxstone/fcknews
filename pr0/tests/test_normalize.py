"""Tests de normalización (C2, C3, C5)."""

from __future__ import annotations

import unittest

from ine_probe import codes
from ine_probe.catalog import get_table
from ine_probe.contract import ApiError, ErrorCode
from ine_probe.normalize import normalize_series

from tests import support


class NormalizeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.units = codes.parse_units(support.raw("UNIDADES"))
        cls.scales = codes.parse_scales(support.raw("ESCALAS"))
        cls.table = get_table("24077")

    def _series(self, observations: list[dict], **overrides) -> dict:
        raw = {
            "COD": "TEST0001",
            "Nombre": "Nacional. Índice general. Índice. ",
            "FK_Unidad": 133,
            "FK_Escala": 1,
            "MetaData": [
                {"Id": 16473, "FK_Variable": 349, "Nombre": "Nacional", "Codigo": "00"},
                {"Id": 83, "FK_Variable": 3, "Nombre": "Índice", "Codigo": "0"},
            ],
            "Data": observations,
        }
        raw.update(overrides)
        return raw

    def _obs(self, month: int, value, *, year: int = 2026, secret: bool = False) -> dict:
        return {
            "Fecha": codes.local_midnight_ms(year, month),
            "FK_Periodo": month,
            "Anyo": year,
            "Valor": value,
            "Secreto": secret,
        }

    def test_observed_missing_and_suppressed(self) -> None:
        raw = self._series([self._obs(1, 1.5), self._obs(2, None), self._obs(3, 9.9, secret=True)])
        series, warnings = normalize_series(raw, self.table, self.units, self.scales)
        statuses = [obs["status"] for obs in series["observations"]]
        self.assertEqual(statuses, ["observed", "missing", "suppressed"])
        self.assertIsNone(series["observations"][1]["value"])
        self.assertIsNone(series["observations"][2]["value"])
        self.assertEqual(warnings, [])

    def test_unit_and_scale(self) -> None:
        series, _ = normalize_series(self._series([self._obs(1, 1.0)]), self.table, self.units, self.scales)
        self.assertEqual(series["unit"]["label"], "Índice")
        self.assertEqual(series["scale"], 1.0)
        self.assertIsNone(series["decimals"])

    def test_unknown_unit_is_declared(self) -> None:
        raw = self._series([self._obs(1, 1.0)], FK_Unidad=99999)
        series, warnings = normalize_series(raw, self.table, self.units, self.scales)
        self.assertIsNone(series["unit"])
        self.assertIn("UNIT_UNKNOWN", [w["code"] for w in warnings])

    def test_unknown_variable_is_explicit(self) -> None:
        raw = self._series(
            [self._obs(1, 1.0)],
            MetaData=[{"Id": 1, "FK_Variable": 424242, "Nombre": "X", "Codigo": "0"}],
        )
        series, _ = normalize_series(raw, self.table, self.units, self.scales)
        self.assertEqual(series["dimensions"][0]["variable"], "var:424242")

    def test_t3_period_code(self) -> None:
        raw = self._series(
            [
                {
                    "Fecha": "2026-04-01T00:00:00.000+02:00",
                    "T3_Periodo": "M04",
                    "Anyo": 2026,
                    "Valor": 2.5,
                }
            ],
            T3_Unidad=133,
            T3_Escala=1,
        )
        series, _ = normalize_series(raw, self.table, self.units, self.scales)
        self.assertEqual(series["observations"][0]["period"]["label"], "2026-04")

    def test_invalid_month_is_schema_error(self) -> None:
        raw = self._series(
            [{"Fecha": 0, "FK_Periodo": 13, "Anyo": 2026, "Valor": 1.0, "Secreto": False}]
        )
        with self.assertRaises(ApiError) as ctx:
            normalize_series(raw, self.table, self.units, self.scales)
        self.assertEqual(ctx.exception.code, ErrorCode.SOURCE_SCHEMA_CHANGED)

    def test_fecha_mismatch_is_declared(self) -> None:
        raw = self._series([self._obs(1, 1.0)])
        raw["Data"][0]["Fecha"] = codes.local_midnight_ms(2019, 1)
        series, warnings = normalize_series(raw, self.table, self.units, self.scales)
        self.assertEqual(series["observations"][0]["period"]["label"], "2026-01")
        self.assertIn("SOURCE_LIMITATION", [w["code"] for w in warnings])

    def test_duplicate_period_is_schema_error(self) -> None:
        raw = self._series([self._obs(1, 1.0), self._obs(1, 2.0)])
        with self.assertRaises(ApiError):
            normalize_series(raw, self.table, self.units, self.scales)


if __name__ == "__main__":
    unittest.main()
