"""Tests de validación, errores y hash (C4, C15, C16)."""

from __future__ import annotations

import copy
import unittest

from ine_probe import settings
from ine_probe.contract import (
    ApiError,
    ErrorCode,
    canonical_json,
    dataset_version,
    origin_status_to_code,
    query_hash,
    validate_query_spec,
    validate_result,
)

from tests import support

KNOWN = {"24077", "24078", "76141"}


class ValidationTest(unittest.TestCase):
    def test_origin_status_mapping(self) -> None:
        self.assertEqual(origin_status_to_code(404), ErrorCode.NOT_FOUND)
        self.assertEqual(origin_status_to_code(400), ErrorCode.INVALID_QUERY)
        self.assertEqual(origin_status_to_code(429), ErrorCode.SOURCE_RATE_LIMITED)
        self.assertEqual(origin_status_to_code(500), ErrorCode.SOURCE_UNAVAILABLE)
        self.assertEqual(origin_status_to_code(503), ErrorCode.SOURCE_UNAVAILABLE)

    def test_api_error_problem_shape(self) -> None:
        error = ApiError(ErrorCode.SOURCE_TIMEOUT, 504, "tarde", retryable=True)
        problem = error.to_problem()
        self.assertEqual(problem["code"], "SOURCE_TIMEOUT")
        self.assertEqual(problem["status"], 504)
        self.assertTrue(problem["retryable"])
        self.assertIn("title", problem)
        self.assertIn("type", problem)

    def test_unknown_table(self) -> None:
        with self.assertRaises(ApiError) as ctx:
            validate_query_spec(support.spec("999", ["A"]), KNOWN)
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_QUERY)
        self.assertEqual(ctx.exception.field_errors[0]["field"], "tableId")

    def test_bad_date_order(self) -> None:
        with self.assertRaises(ApiError):
            validate_query_spec(support.spec("24077", ["A"], **{"from": "2026-02-01", "to": "2026-01-01"}), KNOWN)

    def test_bad_date_format(self) -> None:
        with self.assertRaises(ApiError):
            validate_query_spec(support.spec("24077", ["A"], **{"from": "01/02/2026"}), KNOWN)

    def test_duplicate_series(self) -> None:
        with self.assertRaises(ApiError) as ctx:
            validate_query_spec(support.spec("24077", ["A", "A"]), KNOWN)
        self.assertEqual(ctx.exception.field_errors[0]["field"], "series")

    def test_include_suppressed_must_be_false(self) -> None:
        with self.assertRaises(ApiError):
            validate_query_spec(support.spec("24077", ["A"], includeSuppressed=True), KNOWN)

    def test_format_must_be_long(self) -> None:
        with self.assertRaises(ApiError):
            validate_query_spec(support.spec("24077", ["A"], format="wide"), KNOWN)

    def test_valid_spec_is_normalized(self) -> None:
        normalized = validate_query_spec(
            support.spec("24077", ["B", "A"], **{"from": "2024-01-01"}), KNOWN
        )
        self.assertEqual(normalized["series"], ["B", "A"])
        self.assertEqual(normalized["from"], "2024-01-01")
        self.assertEqual(normalized["contract"], settings.CONTRACT_VERSION)

    def test_hash_ignores_series_order(self) -> None:
        a = query_hash(support.spec("24078", ["A", "B"]))
        b = query_hash(support.spec("24078", ["B", "A"]))
        self.assertEqual(a, b)

    def test_hash_changes_with_parameters(self) -> None:
        base = query_hash(support.spec("24078", ["A"]))
        self.assertNotEqual(base, query_hash(support.spec("24078", ["A"], **{"from": "2025-01-01"})))
        self.assertNotEqual(base, query_hash(support.spec("24077", ["A"])))

    def test_canonical_json_is_stable(self) -> None:
        self.assertEqual(canonical_json({"b": 1, "a": [2]}), '{"a":[2],"b":1}')

    def test_dataset_version_changes_with_bytes(self) -> None:
        self.assertEqual(dataset_version([b"a", b"b"]), dataset_version([b"a", b"b"]))
        self.assertNotEqual(dataset_version([b"a"]), dataset_version([b"b"]))


class ResultInvariantsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.valid = support.golden("f1_24077_nacional")

    def test_valid_golden_passes(self) -> None:
        validate_result(self.valid)

    def test_missing_provenance_fails(self) -> None:
        broken = copy.deepcopy(self.valid)
        broken["provenance"].pop("sourceUrl")
        with self.assertRaises(ValueError):
            validate_result(broken)

    def test_missing_attribution_fails(self) -> None:
        broken = copy.deepcopy(self.valid)
        broken.pop("attribution")
        with self.assertRaises(ValueError):
            validate_result(broken)

    def test_observed_without_value_fails(self) -> None:
        broken = copy.deepcopy(self.valid)
        broken["series"][0]["observations"][0]["value"] = None
        with self.assertRaises(ValueError):
            validate_result(broken)

    def test_suppressed_with_value_fails(self) -> None:
        broken = copy.deepcopy(self.valid)
        observation = broken["series"][0]["observations"][0]
        observation["status"] = "suppressed"
        observation["value"] = 1.0
        with self.assertRaises(ValueError):
            validate_result(broken)

    def test_unknown_warning_code_fails(self) -> None:
        broken = copy.deepcopy(self.valid)
        broken["warnings"][0]["code"] = "INVENTED"
        with self.assertRaises(ValueError):
            validate_result(broken)

    def test_bad_status_fails(self) -> None:
        broken = copy.deepcopy(self.valid)
        broken["status"] = "ready"
        with self.assertRaises(ValueError):
            validate_result(broken)


if __name__ == "__main__":
    unittest.main()
