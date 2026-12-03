import http.client
import gzip
import io
import json
import threading
import unittest
from http.server import ThreadingHTTPServer

from PIL import Image, ImageDraw

from server import EditorHandler, ENGINE_SLOT, MAX_BYTES


class LocalEditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), EditorHandler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.httpd.server_port, timeout=30)
        try:
            conn.request(method, path, body, headers or {})
            response = conn.getresponse()
            return response.status, response.getheader("Content-Type"), response.read()
        finally:
            conn.close()

    def test_editor_and_cutouts(self):
        status, _, html = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b'id="file-picker"', html)
        origin = f"http://127.0.0.1:{self.httpd.server_port}".encode()
        self.assertIn(b'rel="canonical" href="' + origin + b'/"', html)
        status, _, guide = self.request("GET", "/guide.html")
        self.assertEqual(status, 200)
        self.assertIn(b'rel="canonical" href="' + origin + b'/guide.html"', guide)
        status, _, robots = self.request("GET", "/robots.txt")
        self.assertEqual(status, 200)
        self.assertIn(b"Disallow: /", robots)
        status, _, sitemap = self.request("GET", "/sitemap.xml")
        self.assertEqual(status, 200)
        self.assertIn(origin + b"/guide.html", sitemap)
        status, mime, body = self.request("GET", "/page-that-does-not-exist")
        self.assertEqual((status, mime), (404, "text/html; charset=utf-8"))
        self.assertIn(b"Back to the editor", body)
        for fmt in ("PNG", "JPEG", "WEBP"):
            with self.subTest(fmt=fmt):
                source = Image.new("RGB", (168, 112), "#325831")
                ImageDraw.Draw(source).ellipse((34, 16, 134, 96), fill="#ffad24")
                file = io.BytesIO()
                opts = {}
                if fmt == "JPEG":
                    exif = source.getexif()
                    exif[274] = 6
                    opts["exif"] = exif
                source.save(file, fmt, **opts)
                status, mime, body = self.request("POST", "/api/cutout", file.getvalue())
                self.assertEqual((status, mime), (200, "image/png"))
                with Image.open(io.BytesIO(body)) as result:
                    self.assertEqual(result.size, (112, 168) if fmt == "JPEG" else (168, 112))
                    self.assertEqual(result.mode, "RGBA")
                    self.assertLess(result.getpixel((1, 1))[3], 20)
                    self.assertGreater(result.getpixel((result.width // 2, result.height // 2))[3], 230)

    def test_compressed_text_asset_contract(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.httpd.server_port, timeout=30)
        try:
            conn.request("GET", "/studio.css", headers={"Accept-Encoding": "gzip"})
            response = conn.getresponse()
            compressed = response.read()
            self.assertEqual(response.getheader("Content-Encoding"), "gzip")
            self.assertIn("Accept-Encoding", response.getheader("Vary"))
            self.assertEqual(int(response.getheader("Content-Length")), len(compressed))
            self.assertIn(b"@font-face", gzip.decompress(compressed))
        finally:
            conn.close()

    def test_rejections_and_recovery(self):
        for path, data, headers, expected in (
            ("/api/cutout", b"", {}, 400),
            ("/api/cutout", b"invalid image", {}, 415),
            ("/api/cutout", b"", {"Content-Length": str(MAX_BYTES + 1)}, 413),
            ("/api/cutout", b"x", {"Origin": "https://example.invalid"}, 403),
            ("/api/cutout?refine=invalid", b"x", {}, 400),
            ("/api/cutout?model=unknown", b"x", {}, 400),
        ):
            with self.subTest(expected=expected):
                status, mime, body = self.request("POST", path, data, headers)
                self.assertEqual((status, mime), (expected, "application/json"))
                self.assertTrue(json.loads(body)["error"])
        with ENGINE_SLOT:
            status, _, _ = self.request("POST", "/api/cutout", b"x")
            self.assertEqual(status, 429)
        # A failed request releases the worker for the following file.
        transparent = Image.new("RGBA", (8, 5))
        file = io.BytesIO()
        transparent.save(file, "PNG")
        status, _, body = self.request("POST", "/api/cutout?refine=0", file.getvalue())
        self.assertEqual(status, 200)
        with Image.open(io.BytesIO(body)) as result:
            self.assertEqual(result.getchannel("A").getextrema(), (0, 0))


if __name__ == "__main__":
    unittest.main()
