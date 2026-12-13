"""Caché TTL mínima (contrato §9). Sin persistencia: PR 0 solo valida la semántica."""

from __future__ import annotations

import time
from typing import Any, Callable


class TTLCache:
    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._data: dict[str, tuple[Any, float, float]] = {}

    def put(self, key: str, value: Any, ttl_s: float) -> None:
        self._data[key] = (value, self._clock(), ttl_s)

    def get(self, key: str) -> tuple[Any, float, bool] | None:
        """Devuelve (valor, antigüedad_s, stale) o None si no existe."""
        entry = self._data.get(key)
        if entry is None:
            return None
        value, stored_at, ttl_s = entry
        age = self._clock() - stored_at
        return value, age, age > ttl_s

    def invalidate(self, key: str) -> None:
        self._data.pop(key, None)

    def clear(self) -> None:
        self._data.clear()
