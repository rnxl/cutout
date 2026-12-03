"""Hosted HTTP contract, admission, recovery and transport-buffer checks."""

import http.client
import gzip
import io
import random
import socket
import threading
import unittest
from unittest.mock import patch

from PIL import Image
from waitress import create_server
from waitress.adjustments import Adjustments
from waitress.parser import HTTPRequestParser

import hosted_server as hosted
from engine import EngineUnavailable


ORIGIN = "https://cutout.example.test"


def png(mode="RGBA", size=(12, 8)):
    output = io.BytesIO()
    with Image.new(mode, size, (120, 90, 40, 128) if mode == "RGBA" else (120, 90, 40)) as image:
        image.save(output, "PNG")
    return output.getvalue()


def fake_cutout(source, **_options):
    return source.convert("RGBA")


class HostedServerTests(unittest.TestCase):
    def setUp(self):
        self.app = hosted.create_app({"CUTOUT_PUBLIC_ORIGIN": ORIGIN})
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def post(self, data=None, path="/api/cutout", **kwargs):
        headers = kwargs.pop("headers", {})
        headers.setdefault("Origin", ORIGIN)
        return self.client.post(path, base_url=ORIGIN, data=png() if data is None else data,
                                content_type="image/png", headers=headers, **kwargs)

    def test_compressed_html_keeps_hosted_metadata_and_exact_length(self):
        response = self.client.get("/", base_url=ORIGIN, headers={"Accept-Encoding": "gzip"})
        self.assertEqual(response.headers["Content-Encoding"], "gzip")
        self.assertIn("Accept-Encoding", response.headers["Vary"])
        self.assertEqual(int(response.headers["Content-Length"]), len(response.data))
        html = gzip.decompress(response.data)
        self.assertIn(b'canonical" href="https://cutout.example.test/"', html)
        self.assertIn(b"Processed on this server", html)
        identity = self.client.get("/", base_url=ORIGIN, headers={"Accept-Encoding": "gzip;q=0, *;q=1"})
        self.assertNotIn("Content-Encoding", identity.headers)
        self.assertEqual(identity.data, html)

    def test_explicit_origin_and_fail_closed_configuration(self):
        for value in ("http://cutout.example.test", "https://cutout.example.test/", "https://name:secret@cutout.example.test",
                      "https://cutout.example.test/path", "https://cutout.example.test?", "https://cutout.example.test#",
                      "https://cutout.example.test:0", "https://cutout.example.test:65536", "https://bad host.test",
                      "https://-bad.test", "https://cutout.example.test\\evil", "https://cutout.example.test:"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                hosted.create_app({"CUTOUT_PUBLIC_ORIGIN": value})
        for env in ({"CUTOUT_INDEXING": "1"}, {"CUTOUT_INDEXING": "yes"}, {"CUTOUT_ENABLE_DETAIL": "yes"},
                    {"PORT": "0"}, {"PORT": "65536"}, {"PORT": "bad"}):
            with self.subTest(env=env), self.assertRaises(ValueError):
                hosted.create_app(env)

    def test_canonical_sitemap_and_indexing(self):
        for path, canonical in (("/", "/"), ("/index.html", "/"), ("/guide.html", "/guide.html")):
            response = self.client.get(path, base_url=ORIGIN)
            self.assertEqual(response.status_code, 200)
            self.assertIn(f'rel="canonical" href="{ORIGIN}{canonical}"'.encode(), response.data)
            self.assertNotIn(b"127.0.0.1", response.data)
            self.assertEqual(response.headers["X-Robots-Tag"], "noindex, nofollow")
        self.assertIn((ORIGIN + "/guide.html").encode(), self.client.get("/sitemap.xml", base_url=ORIGIN).data)
        self.assertIn(b"Disallow: /\n", self.client.get("/robots.txt", base_url=ORIGIN).data)
        indexed = hosted.create_app({"CUTOUT_PUBLIC_ORIGIN": ORIGIN, "CUTOUT_INDEXING": "1"}).test_client()
        self.assertNotIn("X-Robots-Tag", indexed.get("/", base_url=ORIGIN).headers)
        self.assertIn(b"Allow: /\nDisallow: /api/", indexed.get("/robots.txt", base_url=ORIGIN).data)
        self.assertIn("X-Robots-Tag", indexed.get("/healthz", base_url=ORIGIN).headers)

    def test_local_default_and_port(self):
        local = hosted.create_app({})
        self.assertEqual(hosted.waitress_options(local, {})["host"], "127.0.0.1")
        response = local.test_client().get("/", base_url="http://127.0.0.1:8766")
        self.assertIn(b'http://127.0.0.1:8766/"', response.data)
        self.assertIn("X-Robots-Tag", response.headers)
        robots = local.test_client().get("/robots.txt", base_url="http://127.0.0.1:8766")
        self.assertIn(b"Disallow: /", robots.data)

    def test_host_and_forwarded_host_rejected(self):
        for host in ("evil.example.test", "cutout.example.test.evil.test", "cutout.example.test:8443", ""):
            response = self.client.get("/", base_url=ORIGIN, environ_overrides={"HTTP_HOST": host})
            self.assertEqual(response.status_code, 400, host)
        response = self.client.get("/", base_url=ORIGIN, headers={"X-Forwarded-Host": "evil.example.test"})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(b"evil.example.test", response.data)
        response = self.client.get("/", base_url=ORIGIN, headers={"Host": "cutout.example.test:443"})
        self.assertEqual(response.status_code, 200)

    def test_same_origin_required_and_no_cors(self):
        with patch.object(hosted, "remove_background", fake_cutout):
            for origin in (None, "null", "https://other.example.test", ORIGIN + "/", "http://cutout.example.test"):
                headers = {} if origin is None else {"Origin": origin}
                response = self.client.post("/api/cutout", data=png(), base_url=ORIGIN,
                                            content_type="image/png", headers=headers)
                self.assertEqual(response.status_code, 403)
                self.assertNotIn("Access-Control-Allow-Origin", response.headers)
            self.assertEqual(self.post(headers={"Sec-Fetch-Site": "cross-site"}).status_code, 403)
            self.assertEqual(self.post().status_code, 200)

    def test_png_contract_and_private_response(self):
        with patch.object(hosted, "remove_background", wraps=fake_cutout) as remover:
            response = self.post(path="/api/cutout?refine=0&model=fast")
        self.assertEqual((response.status_code, response.mimetype), (200, "image/png"))
        self.assertEqual(remover.call_args.kwargs, {"refine": False, "model": "fast"})
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertIn("noindex", response.headers["X-Robots-Tag"])
        with Image.open(io.BytesIO(response.data)) as image:
            self.assertEqual((image.mode, image.size), ("RGBA", (12, 8)))
            self.assertEqual(image.getchannel("A").getextrema(), (128, 128))

    def test_upload_rejections_and_options(self):
        for data, path, expected in ((b"not an image", "/api/cutout", 415),
                                     (png(), "/api/cutout?refine=2", 400), (png(), "/api/cutout?model=missing", 400),
                                     (png(), "/api/cutout?refine=0&refine=1", 400),
                                     (png(), "/api/cutout?model=fast&model=fast", 400),
                                     (png(), "/api/cutout?unknown=1", 400), (png(), "/api/cutout?model=detail", 503)):
            with self.subTest(path=path, expected=expected):
                response = self.post(data, path)
                self.assertEqual(response.status_code, expected)
                self.assertIn("error", response.json)
        response = self.post(environ_overrides={"CONTENT_LENGTH": str(hosted.MAX_BYTES + 1)})
        self.assertEqual(response.status_code, 413)
        self.assertEqual(self.post(environ_overrides={"CONTENT_LENGTH": ""}).status_code, 411)
        self.assertEqual(self.post(b"", environ_overrides={"CONTENT_LENGTH": "0"}).status_code, 400)
        self.assertEqual(self.post(environ_overrides={"CONTENT_LENGTH": "-1"}).status_code, 400)
        self.assertEqual(self.post(headers={"Transfer-Encoding": "chunked"}).status_code, 400)
        response = self.client.post("/api/cutout", data=png(), base_url=ORIGIN,
                                    content_type="multipart/form-data", headers={"Origin": ORIGIN})
        self.assertEqual(response.status_code, 415)
        with patch.object(hosted, "decode_image", side_effect=hosted.RequestError(413, "Resize your image to 16 megapixels or less.")):
            self.assertEqual(self.post().status_code, 413)

    def test_busy_and_failures_release_slot(self):
        slot = self.app.extensions["cutout_slot"]
        with slot:
            response = self.post()
            self.assertEqual(response.status_code, 429)
            self.assertEqual(response.headers["Retry-After"], "5")
        for exception, status in ((EngineUnavailable("operator secret"), 503), (RuntimeError("photo bytes secret"), 500)):
            with patch.object(hosted, "remove_background", side_effect=exception), patch.object(self.app.logger, "error") as log:
                response = self.post()
                self.assertEqual(response.status_code, status)
                self.assertNotIn(b"secret", response.data)
                self.assertNotIn("secret", str(log.call_args))
            with patch.object(hosted, "remove_background", fake_cutout):
                self.assertEqual(self.post().status_code, 200)

    def test_overlapping_requests_receive_429(self):
        started, finish = threading.Event(), threading.Event()
        result = []

        def slow_cutout(source, **kwargs):
            started.set()
            if not finish.wait(5):
                raise TimeoutError
            return fake_cutout(source, **kwargs)

        def first_request():
            with self.app.test_client() as client:
                result.append(client.post("/api/cutout", base_url=ORIGIN, data=png(),
                                          content_type="image/png", headers={"Origin": ORIGIN}).status_code)

        with patch.object(hosted, "remove_background", slow_cutout):
            thread = threading.Thread(target=first_request)
            thread.start()
            try:
                self.assertTrue(started.wait(5))
                self.assertEqual(self.post().status_code, 429)
            finally:
                finish.set()
                thread.join(5)
        self.assertEqual(result, [200])

    def test_real_404_traversal_and_health(self):
        for path in ("/missing-page", "/../engine.py", "/%2e%2e/engine.py", "/.env", "/models/u2netp.onnx"):
            response = self.client.get(path, base_url=ORIGIN)
            self.assertEqual(response.status_code, 404, path)
            self.assertIn(b"Back to the editor", response.data)
        self.assertEqual(self.post(path="/api/missing").status_code, 404)
        response = self.client.get("/healthz", base_url=ORIGIN)
        self.assertEqual((response.status_code, response.json["model_files"]), (200, "verified"))
        self.assertEqual(response.json["inference"], "not_checked")
        with patch.object(hosted, "verify_model", side_effect=FileNotFoundError):
            missing = hosted.create_app({"CUTOUT_PUBLIC_ORIGIN": ORIGIN}).test_client()
        self.assertEqual(missing.get("/healthz", base_url=ORIGIN).status_code, 503)

    def test_hosted_copy_and_optional_detail(self):
        for path in ("/", "/guide.html", "/missing"):
            text = self.client.get(path, base_url=ORIGIN).get_data(as_text=True)
            self.assertIn("Processed on this server", text)
            self.assertNotIn("Runs on your computer", text)
            self.assertNotIn("background locally", text)
            self.assertNotIn("local background removal", text)
        for path in ("/", "/guide.html"):
            text = self.client.get(path, base_url=ORIGIN).get_data(as_text=True)
            self.assertIn("uploaded to this server", text)
            self.assertIn("processing in memory", text)
            self.assertIn("does not save uploaded photos", text)
        self.assertIn(b'<option value="detail" disabled>', self.client.get("/", base_url=ORIGIN).data)
        self.assertNotIn(b"local server", self.client.get("/studio.js", base_url=ORIGIN).data)
        self.assertNotIn(b"installed on this computer", self.client.get("/", base_url=ORIGIN).data)
        script = self.client.get("/studio.js", base_url=ORIGIN).data
        self.assertNotIn(b"installed on this computer", script)
        self.assertIn(b"installed on this server", script)
        detail = hosted.create_app({"CUTOUT_PUBLIC_ORIGIN": ORIGIN, "CUTOUT_ENABLE_DETAIL": "1"}).test_client()
        self.assertNotIn(b'<option value="detail" disabled>', detail.get("/", base_url=ORIGIN).data)
        with patch.object(hosted, "remove_background", wraps=fake_cutout) as remover:
            response = detail.post("/api/cutout?model=detail", base_url=ORIGIN, data=png(),
                                   content_type="image/png", headers={"Origin": ORIGIN})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(remover.call_args.kwargs["model"], "detail")


class WaitressTransportTests(unittest.TestCase):
    """Exercise a real socket using the same production buffer configuration."""

    @classmethod
    def setUpClass(cls):
        # Reserve a socket before constructing the app so its strict local
        # authority is the port the transport really listens on.
        cls.sock = socket.socket()
        cls.sock.bind(("127.0.0.1", 0))
        cls.sock.listen(8)
        cls.port = cls.sock.getsockname()[1]
        cls.origin = f"http://127.0.0.1:{cls.port}"
        cls.app = hosted.create_app({"PORT": str(cls.port)})
        options = hosted.waitress_options(cls.app, {})
        options.pop("host")
        options.pop("port")
        options["asyncore_loop_timeout"] = 0.05
        cls.httpd = create_server(cls.app, sockets=[cls.sock], **options)
        cls.thread = threading.Thread(target=cls.httpd.run, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.task_dispatcher.shutdown()
        cls.httpd.close()
        cls.thread.join(2)

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            connection.request(method, path, body, headers or {})
            response = connection.getresponse()
            return response.status, response.getheaders(), response.read()
        finally:
            connection.close()

    def test_http_and_buffer_privacy(self):
        self.assertEqual(self.request("GET", "/healthz")[0], 200)
        # Incompressible pixels exceed both Waitress's normal 512 KiB upload
        # and 1 MiB response spool thresholds, using a small synthetic image.
        data_buffer = io.BytesIO()
        with Image.frombytes("RGBA", (640, 480), random.Random(2026).randbytes(640 * 480 * 4)) as source:
            source.save(data_buffer, "PNG")
        data = data_buffer.getvalue()
        self.assertGreater(len(data), 1024 * 1024)
        with patch("tempfile.TemporaryFile", side_effect=AssertionError("Photo bytes spooled to disk")), \
                patch.object(hosted, "remove_background", fake_cutout):
            status, headers, result = self.request("POST", "/api/cutout", data,
                                                   {"Origin": self.origin, "Content-Type": "image/png"})
        self.assertEqual(status, 200)
        self.assertEqual(dict(headers)["Content-Type"], "image/png")
        with Image.open(io.BytesIO(result)) as image:
            self.assertEqual(image.size, (640, 480))
        options = hosted.waitress_options(self.app, {})
        self.assertGreater(options["inbuf_overflow"], hosted.MAX_BYTES)
        self.assertGreater(options["outbuf_overflow"], hosted.MAX_OUTPUT_BYTES)
        self.assertEqual(options["max_request_body_size"], hosted.MAX_BYTES + 1)
        self.assertFalse(options["expose_tracebacks"])

    def test_transport_rejects_large_body_before_reading(self):
        status, _, _ = self.request("POST", "/api/cutout", b"",
                                    {"Origin": self.origin, "Content-Type": "image/png",
                                     "Content-Length": str(hosted.MAX_BYTES + 1)})
        self.assertEqual(status, 413)

    def test_transport_accepts_exact_limit_without_spooling(self):
        encoded = png()
        data = encoded + b"\0" * (hosted.MAX_BYTES - len(encoded))
        with patch("tempfile.TemporaryFile", side_effect=AssertionError("Photo bytes spooled to disk")), \
                patch.object(hosted, "remove_background", fake_cutout):
            status, _, result = self.request("POST", "/api/cutout", data,
                                             {"Origin": self.origin, "Content-Type": "image/png"})
        self.assertEqual(status, 200)
        with Image.open(io.BytesIO(result)) as image:
            self.assertEqual(image.size, (12, 8))

    def test_chunked_over_limit_rejection_never_spools(self):
        parser = HTTPRequestParser(Adjustments(**hosted.waitress_options(self.app, {})))
        parser.received(b"POST /api/cutout HTTP/1.1\r\nHost: 127.0.0.1\r\nTransfer-Encoding: chunked\r\n\r\n")
        chunk = b"\0" * 8192
        with patch("tempfile.TemporaryFile", side_effect=AssertionError("Rejected photo bytes spooled to disk")):
            parser.received(f"{hosted.MAX_BYTES + 8192:x}\r\n".encode())
            while not parser.completed:
                parser.received(chunk)
        self.assertEqual(parser.error.code, 413)
        parser.body_rcv.buf.close()

    def test_transport_uses_actual_engine(self):
        # Transparent input exercises the real engine's alpha preservation
        # without loading an expensive model during concurrent visual QA.
        data = io.BytesIO()
        Image.new("RGBA", (8, 5), (0, 0, 0, 0)).save(data, "PNG")
        status, _, result = self.request("POST", "/api/cutout", data.getvalue(),
                                        {"Origin": self.origin, "Content-Type": "image/png"})
        self.assertEqual(status, 200)
        with Image.open(io.BytesIO(result)) as image:
            self.assertEqual(image.getchannel("A").getextrema(), (0, 0))


if __name__ == "__main__":
    unittest.main()
