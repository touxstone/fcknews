"""Tests de la caché TTL (C8, parcial: sin capa HTTP)."""

from __future__ import annotations

import unittest

from ine_probe.cache import TTLCache


class FakeClock:
    def __init__(self) -> None:
        self.now = 1_000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class CacheTest(unittest.TestCase):
    def setUp(self) -> None:
        self.clock = FakeClock()
        self.cache = TTLCache(clock=self.clock)

    def test_miss(self) -> None:
        self.assertIsNone(self.cache.get("nope"))

    def test_hit_within_ttl(self) -> None:
        self.cache.put("k", {"a": 1}, ttl_s=60)
        self.clock.advance(30)
        value, age, stale = self.cache.get("k")
        self.assertEqual(value, {"a": 1})
        self.assertEqual(age, 30)
        self.assertFalse(stale)

    def test_stale_after_ttl(self) -> None:
        self.cache.put("k", {"a": 1}, ttl_s=60)
        self.clock.advance(61)
        value, age, stale = self.cache.get("k")
        self.assertTrue(stale)
        self.assertEqual(age, 61)

    def test_invalidate(self) -> None:
        self.cache.put("k", 1, ttl_s=60)
        self.cache.invalidate("k")
        self.assertIsNone(self.cache.get("k"))


if __name__ == "__main__":
    unittest.main()
