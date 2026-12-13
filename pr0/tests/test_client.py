"""Tests del cliente HTTP contra un origen falso local (C6, C7, C9, C18)."""

from __future__ import annotations

import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ine_probe.client import FixtureClient, HttpClient
from ine_probe.contract import ApiError, ErrorCode

from tests import support


class _Handler(BaseHTTPRequestHandler):
    flaky_count = 0
    lock = threading.Lock()

    def log_message(self, *args):  # silencio en la salida de tests
        return

    def _send(self, status: int, body: bytes, content_type: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict) -> None:
        self._send(status, json.dumps(payload).encode("utf-8"))

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?")[0]
        if path == "/ok":
            self._json(200, {"ok": True})
        elif path == "/r1":
            self.send_response(302)
            self.send_header("Location", "/r2")
            self.end_headers()
        elif path == "/r2":
            self.send_response(302)
            self.send_header("Location", "/ok")
            self.end_headers()
        elif path == "/loop":
            self.send_response(302)
            self.send_header("Location", "/loop")
            self.end_headers()
        elif path == "/slow":
            time.sleep(0.25)
            self._json(200, {"slow": True})
        elif path == "/flaky":
            with _Handler.lock:
                _Handler.flaky_count += 1
                count = _Handler.flaky_count
            if count <= 2:
                self._json(500, {"error": "boom"})
            else:
                self._json(200, {"attempt": count})
        elif path == "/missing":
            self._send(404, b"<html>not found</html>", "text/html")
        elif path == "/boom":
            self._json(503, {"error": "unavailable"})
        elif path == "/big":
            self._json(200, {"padding": "x" * 10_000})
        elif path == "/html":
            self._send(200, b"<html>no json</html>", "text/html")
        else:
            self._json(404, {"error": "unknown route"})


class HttpClientTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}/"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def client(self, **kwargs) -> HttpClient:
        options = {"timeout": 1.0, "retry_base_s": 0.01, "max_retries": 2}
        options.update(kwargs)
        return HttpClient(self.base_url, **options)

    def test_json_ok(self) -> None:
        response = self.client().get("ok")
        self.assertEqual(response.status, 200)
        self.assertEqual(response.json(), {"ok": True})
        self.assertEqual(response.redirects, 0)

    def test_redirects_are_followed_and_counted(self) -> None:
        response = self.client().get("r1")
        self.assertEqual(response.json(), {"ok": True})
        self.assertEqual(response.redirects, 2)
        self.assertTrue(response.url.endswith("/ok"))

    def test_redirect_limit(self) -> None:
        with self.assertRaises(ApiError) as ctx:
            self.client(max_redirects=1).get("r1")
        self.assertEqual(ctx.exception.code, ErrorCode.SOURCE_UNAVAILABLE)
        self.assertFalse(ctx.exception.retryable)

    def test_redirect_loop_is_cut(self) -> None:
        with self.assertRaises(ApiError) as ctx:
            self.client(max_redirects=2).get("loop")
        self.assertEqual(ctx.exception.code, ErrorCode.SOURCE_UNAVAILABLE)
        self.assertIn("redirecciones", ctx.exception.detail)

    def test_timeout(self) -> None:
        with self.assertRaises(ApiError) as ctx:
            self.client(timeout=0.05, max_retries=0).get("slow")
        self.assertEqual(ctx.exception.code, ErrorCode.SOURCE_TIMEOUT)
        self.assertTrue(ctx.exception.retryable)

    def test_retry_then_success(self) -> None:
        _Handler.flaky_count = 0
        response = self.client(max_retries=2).get("flaky")
        self.assertEqual(response.status, 200)
        self.assertEqual(_Handler.flaky_count, 3)

    def test_no_retry_on_404(self) -> None:
        client = self.client(max_retries=2)
        with self.assertRaises(ApiError) as ctx:
            client.get("missing")
        self.assertEqual(ctx.exception.code, ErrorCode.NOT_FOUND)
        self.assertEqual(client.attempts, 1)

    def test_503_is_retryable(self) -> None:
        with self.assertRaises(ApiError) as ctx:
            self.client(max_retries=0).get("boom")
        self.assertEqual(ctx.exception.code, ErrorCode.SOURCE_UNAVAILABLE)
        self.assertTrue(ctx.exception.retryable)

    def test_size_limit(self) -> None:
        with self.assertRaises(ApiError) as ctx:
            self.client(max_bytes=100).get("big")
        self.assertEqual(ctx.exception.code, ErrorCode.RESULT_TOO_LARGE)
        self.assertEqual(ctx.exception.status, 413)

    def test_html_with_200_is_a_schema_change(self) -> None:
        with self.assertRaises(ApiError) as ctx:
            self.client().get("html")
        self.assertEqual(ctx.exception.code, ErrorCode.SOURCE_SCHEMA_CHANGED)

    def test_fixture_client_missing_entry(self) -> None:
        client = FixtureClient(support.MANIFEST)
        with self.assertRaises(ApiError) as ctx:
            client.get("NO/EXISTE")
        self.assertEqual(ctx.exception.code, ErrorCode.INTERNAL)


if __name__ == "__main__":
    unittest.main()
