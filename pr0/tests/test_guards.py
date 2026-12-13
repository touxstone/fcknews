"""Tests de las guardas de IA: digesto y guarda numérica (C11, C13)."""

from __future__ import annotations

import unittest

from ine_probe import settings
from ine_probe.guards import (
    build_digest,
    collect_allowed_numbers,
    estimate_tokens,
    foreign_numbers,
)


def _candidate(index: int) -> dict:
    return {
        "seriesId": f"IPC{290000 + index}",
        "tableId": "76141",
        "label": "Comunidad de prueba con una etiqueta deliberadamente larga " * 3,
        "unit": "Índice",
        "periodicity": "monthly",
        "coverage": "2002-01-01/2026-10-01",
    }


class DigestTest(unittest.TestCase):
    def test_digest_is_bounded(self) -> None:
        digest = build_digest([_candidate(i) for i in range(settings.AI_MAX_CANDIDATES)])
        self.assertLessEqual(digest["tokens"], settings.AI_DIGEST_MAX_TOKENS)
        self.assertEqual(digest["count"], settings.AI_MAX_CANDIDATES)
        self.assertNotIn("Data", digest["text"])
        self.assertNotIn("Valor", digest["text"])

    def test_digest_truncates(self) -> None:
        digest = build_digest([_candidate(i) for i in range(40)])
        self.assertEqual(digest["count"], settings.AI_MAX_CANDIDATES)
        self.assertEqual(len(digest["text"].splitlines()), settings.AI_MAX_CANDIDATES + 1)

    def test_digest_is_deterministic(self) -> None:
        candidates = [_candidate(1), _candidate(2)]
        self.assertEqual(build_digest(candidates), build_digest(candidates))

    def test_token_estimate_grows_with_text(self) -> None:
        self.assertLess(estimate_tokens("hola"), estimate_tokens("hola " * 100))


class NumericGuardTest(unittest.TestCase):
    def setUp(self) -> None:
        self.result = {
            "series": [
                {
                    "decimals": 3,
                    "observations": [
                        {"value": 105.651, "period": {"year": 2026}},
                        {"value": 104.978, "period": {"year": 2026}},
                    ],
                }
            ]
        }
        self.allowed = collect_allowed_numbers(self.result)

    def test_exact_value_is_allowed(self) -> None:
        text = "El IPC se situó en 105,651 en 2026."
        self.assertEqual(foreign_numbers(text, self.allowed), [])

    def test_invented_value_is_flagged(self) -> None:
        text = "El IPC se situó en 107,2 en 2026."
        self.assertEqual(foreign_numbers(text, self.allowed), ["107,2"])

    def test_unknown_percentage_is_flagged(self) -> None:
        self.assertEqual(foreign_numbers("un 3,5 % más", self.allowed), ["3,5"])

    def test_thousands_separator_is_understood(self) -> None:
        result = {"series": [{"decimals": 0, "observations": [{"value": 1234, "period": {"year": 2024}}]}]}
        allowed = collect_allowed_numbers(result)
        self.assertEqual(foreign_numbers("1.234 personas en 2024", allowed), [])

    def test_year_is_allowed(self) -> None:
        self.assertEqual(foreign_numbers("en 2026", self.allowed), [])

    def test_series_identifiers_are_not_numbers(self) -> None:
        self.assertEqual(foreign_numbers("IPC290751", self.allowed), [])


if __name__ == "__main__":
    unittest.main()
