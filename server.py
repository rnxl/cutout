"""Serve the editor and its local, CPU-only background removal engine."""

import argparse
import io
import json
import logging
import mimetypes
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from PIL import Image, ImageOps, UnidentifiedImageError

from engine import EngineUnavailable, remove_background
from http_encoding import encode_text
from export_png import encode_png


STATIC = Path(__file__).resolve().parent / "static"
MAX_BYTES = 20 * 1024 * 1024
MAX_PIXELS = 16_000_000
FORMATS = {"PNG", "JPEG", "WEBP"}
ENGINE_SLOT = threading.BoundedSemaphore()


class RequestError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def decode_image(body):
    try:
        with Image.open(io.BytesIO(body), formats=sorted(FORMATS)) as image:
            if image.width * image.height > MAX_PIXELS:
                raise RequestError(413, "Resize your image to 16 megapixels or less.")
            if getattr(image, "is_animated", False):
                raise RequestError(415, "Choose a still image. Animated files are unsupported.")
            image.load()
            return ImageOps.exif_transpose(image)
    except Image.DecompressionBombError as exc:
        raise RequestError(413, "Resize your image to 16 megapixels or less.") from exc
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        raise RequestError(415, "Choose a readable PNG, JPEG, or WebP image.") from exc


class EditorHandler(BaseHTTPRequestHandler):
    server_version = "CutoutBench/1"
    timeout = 30

    def respond(self, status, body, content_type):
        encoding = None
        if self.command in ("GET", "HEAD"):
            body, encoding = encode_text(body, content_type, self.headers.get("Accept-Encoding", ""))
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Vary", "Accept-Encoding")
        if encoding:
            self.send_header("Content-Encoding", encoding)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass  # The browser cancelled or replaced this upload.

    def error(self, status, message):
        self.respond(status, json.dumps({"error": message}).encode(), "application/json")

    def do_GET(self):
        route = unquote(urlsplit(self.path).path)
        # This service binds only to loopback. Advertise the actual port and
        # explicitly discourage indexing instead of inventing a public domain.
        origin = f"http://127.0.0.1:{self.server.server_port}"
        if route == "/robots.txt":
            body = f"User-agent: *\nDisallow: /\nSitemap: {origin}/sitemap.xml\n".encode()
            self.respond(200, body, "text/plain; charset=utf-8")
            return
        if route == "/sitemap.xml":
            body = (f'<?xml version="1.0" encoding="UTF-8"?>'
                    f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                    f'<url><loc>{origin}/</loc></url>'
                    f'<url><loc>{origin}/guide.html</loc></url></urlset>').encode()
            self.respond(200, body, "application/xml; charset=utf-8")
            return
        try:
            candidate = (STATIC / (route.lstrip("/") or "index.html")).resolve()
            if not candidate.is_relative_to(STATIC) or not candidate.is_file():
                raise FileNotFoundError
            body = candidate.read_bytes()
        except (ValueError, OSError):
            not_found = STATIC / "404.html"
            if not_found.is_file():
                self.respond(404, not_found.read_bytes(), "text/html; charset=utf-8")
            else:
                self.error(404, "File not found.")
            return
        if route in ("/", "/index.html", "/guide.html"):
            canonical_path = "/guide.html" if route == "/guide.html" else "/"
            canonical = f'<link rel="canonical" href="{origin}{canonical_path}">\n'.encode()
            body = body.replace(b"</head>", canonical + b"</head>", 1)
        mime = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        self.respond(200, body, mime)

    def do_POST(self):
        url = urlsplit(self.path)
        if url.path != "/api/cutout":
            self.error(404, "Unknown endpoint.")
            return
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if port == 80:
            hosts.update(("127.0.0.1", "localhost"))
        host = self.headers.get("Host", "").lower()
        origin = self.headers.get("Origin")
        if host not in hosts or (origin and origin.lower() != f"http://{host}"):
            self.error(403, "Open the editor on its local address.")
            return
        options = parse_qs(url.query, keep_blank_values=True)
        setting = options.get("refine", ["1"])
        if setting not in (["0"], ["1"]):
            self.error(400, "Use refine=1 or refine=0.")
            return
        model = options.get("model", ["fast"])
        if model not in (["fast"], ["detail"]):
            self.error(400, "Use model=fast or model=detail.")
            return
        if not ENGINE_SLOT.acquire(blocking=False):
            self.error(429, "The engine is working on another image. Try again in a moment.")
            return
        try:
            self.process_upload(refine=setting == ["1"], model=model[0])
        except RequestError as exc:
            self.error(exc.status, str(exc))
        except EngineUnavailable as exc:
            self.error(503, str(exc))
        except TimeoutError:
            self.error(408, "The upload timed out. Select the image again.")
        except Exception:
            logging.exception("Cutout processing failed")
            self.error(500, "Processing failed. Try a smaller image or another photo.")
        finally:
            ENGINE_SLOT.release()

    def process_upload(self, refine, model):
        header = self.headers.get("Content-Length")
        if not header:
            raise RequestError(411, "Include the image byte length.")
        if self.headers.get("Transfer-Encoding") or not header.isascii() or not header.isdecimal() or len(header) > 12:
            raise RequestError(400, "Invalid upload length.")
        length = int(header)
        if length == 0:
            raise RequestError(400, "The uploaded file is empty.")
        if length > MAX_BYTES:
            raise RequestError(413, "Choose an image of 20 MiB or less.")
        body = self.rfile.read(length)
        if len(body) != length:
            raise RequestError(400, "The upload ended before all bytes arrived.")
        with decode_image(body) as source, remove_background(source, refine=refine, model=model) as result:
            output = encode_png(result)
        self.respond(200, output, "image/png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), EditorHandler) as server:
        print(f"Cutout Bench is ready at http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
