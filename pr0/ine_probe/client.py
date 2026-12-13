"""Cliente HTTP con las garantías del contrato (redirecciones, reintentos, tamaño).

También incluye `FixtureClient`, que sirve las respuestas grabadas para que los
tests y la CLI funcionen sin red.
"""

from __future__ import annotations

import json
import random
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

from . import settings
from .contract import ApiError, ErrorCode, origin_status_to_code


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Convierte los 3xx en HTTPError para poder contarlos nosotros."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        return None


@dataclass
class Response:
    body: bytes
    status: int
    url: str
    redirects: int
    content_type: str

    def json(self) -> Any:
        try:
            return json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ApiError(
                ErrorCode.SOURCE_SCHEMA_CHANGED,
                502,
                f"Respuesta no JSON desde {self.url}",
                retryable=False,
            ) from exc


class HttpClient:
    def __init__(
        self,
        base_url: str = settings.BASE_URL,
        *,
        timeout: float = settings.TIMEOUT_S,
        max_redirects: int = settings.MAX_REDIRECTS,
        max_retries: int = settings.MAX_RETRIES,
        max_bytes: int = settings.MAX_BYTES,
        retry_base_s: float = settings.RETRY_BASE_S,
    ) -> None:
        self.base_url = base_url
        self.timeout = timeout
        self.max_redirects = max_redirects
        self.max_retries = max_retries
        self.max_bytes = max_bytes
        self.retry_base_s = retry_base_s
        self._opener = urllib.request.build_opener(_NoRedirect())
        self.attempts = 0  # contador observable para los tests

    # -- API pública --------------------------------------------------------

    def get(self, path: str) -> Response:
        last: ApiError | None = None
        for attempt in range(self.max_retries + 1):
            self.attempts += 1
            try:
                return self._get_once(path)
            except ApiError as err:
                last = err
                if not err.retryable or attempt >= self.max_retries:
                    raise
                self._sleep(attempt)
        assert last is not None
        raise last

    # -- interno ------------------------------------------------------------

    def _sleep(self, attempt: int) -> None:
        delay = self.retry_base_s * (2**attempt) + random.uniform(0, self.retry_base_s)
        time.sleep(delay)

    def _get_once(self, path: str) -> Response:
        url = urljoin(self.base_url, path)
        redirects = 0
        while True:
            request = urllib.request.Request(
                url,
                headers={
                    "User-Agent": settings.USER_AGENT,
                    "Accept": "application/json",
                },
            )
            try:
                with self._opener.open(request, timeout=self.timeout) as response:
                    body = response.read(self.max_bytes + 1)
                    if len(body) > self.max_bytes:
                        raise ApiError(
                            ErrorCode.RESULT_TOO_LARGE,
                            413,
                            f"Respuesta mayor de {self.max_bytes} bytes",
                            retryable=False,
                        )
                    content_type = response.headers.get("Content-Type", "")
                    status = response.status
                    if status == 200 and not _looks_like_json(body, content_type):
                        raise ApiError(
                            ErrorCode.SOURCE_SCHEMA_CHANGED,
                            502,
                            f"Se esperaba JSON y llegó {content_type or 'sin tipo'}",
                            retryable=False,
                        )
                    return Response(body, status, response.geturl(), redirects, content_type)
            except urllib.error.HTTPError as exc:
                location = exc.headers.get("Location") if exc.headers else None
                if exc.code in (301, 302, 303, 307, 308) and location:
                    redirects += 1
                    if redirects > self.max_redirects:
                        raise ApiError(
                            ErrorCode.SOURCE_UNAVAILABLE,
                            502,
                            f"Más de {self.max_redirects} redirecciones desde {path}",
                            retryable=False,
                        ) from exc
                    url = urljoin(url, location)
                    continue
                body = exc.read(self.max_bytes + 1) if exc.fp else b""
                code = origin_status_to_code(exc.code)
                retry_after = None
                if exc.headers and exc.headers.get("Retry-After"):
                    try:
                        retry_after = int(exc.headers["Retry-After"])
                    except ValueError:
                        retry_after = None
                raise ApiError(
                    code,
                    _status_for(code),
                    f"Origen respondió {exc.code} en {url}",
                    retry_after_seconds=retry_after,
                ) from exc
            except (TimeoutError, socket.timeout) as exc:
                raise ApiError(
                    ErrorCode.SOURCE_TIMEOUT, 504, f"Timeout tras {self.timeout}s en {url}"
                ) from exc
            except urllib.error.URLError as exc:
                reason = exc.reason
                if isinstance(reason, (TimeoutError, socket.timeout)):
                    raise ApiError(
                        ErrorCode.SOURCE_TIMEOUT, 504, f"Timeout tras {self.timeout}s en {url}"
                    ) from exc
                raise ApiError(
                    ErrorCode.SOURCE_UNAVAILABLE, 502, f"Error de red en {url}: {reason}"
                ) from exc
            except OSError as exc:
                raise ApiError(
                    ErrorCode.SOURCE_UNAVAILABLE, 502, f"Error de red en {url}: {exc}"
                ) from exc


def _status_for(code: ErrorCode) -> int:
    return {
        ErrorCode.NOT_FOUND: 404,
        ErrorCode.INVALID_QUERY: 400,
        ErrorCode.RESULT_TOO_LARGE: 413,
        ErrorCode.SOURCE_RATE_LIMITED: 429,
        ErrorCode.SOURCE_TIMEOUT: 504,
    }.get(code, 502)


def _looks_like_json(body: bytes, content_type: str) -> bool:
    if "json" in content_type.lower():
        return True
    head = body.lstrip()[:1]
    return head in (b"[", b"{")


class FixtureClient:
    """Sirve respuestas grabadas. No hace red: es el modo por defecto de PR 0."""

    def __init__(self, manifest_path: str | Path) -> None:
        self.manifest_path = Path(manifest_path)
        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        self.recorded_at: str = manifest["recordedAt"]
        self.base_url: str = manifest["baseUrl"]
        self.entries: dict[str, dict[str, Any]] = manifest["entries"]
        self._root = self.manifest_path.parent

    def get(self, path: str) -> Response:
        entry = self.entries.get(path)
        if entry is None:
            raise ApiError(
                ErrorCode.INTERNAL,
                500,
                f"Fixture no grabado para la petición: {path}",
                retryable=False,
            )
        body = (self._root / entry["file"]).read_bytes()
        return Response(
            body=body,
            status=entry["status"],
            url=entry.get("finalUrl", entry["request"]),
            redirects=entry.get("redirects", 0),
            content_type=entry.get("contentType", "application/json"),
        )
