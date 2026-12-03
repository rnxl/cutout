"""Bounded, in-memory Flask/Waitress entrypoint for a hosted Cutout."""

import html
import io
import ipaddress
import logging
import mimetypes
import os
import re
import threading
from urllib.parse import urlsplit

from flask import Flask, Response, jsonify, request
from werkzeug.exceptions import HTTPException

from engine import EngineUnavailable, remove_background
from server import MAX_BYTES, MAX_PIXELS, STATIC, RequestError, decode_image
from setup_model import MODELS, verify_model
from http_encoding import encode_text
from export_png import encode_png


# A 16 MP RGBA PNG fits below this bound, including scanlines and PNG overhead.
MAX_OUTPUT_BYTES = MAX_PIXELS * 5 + 1024 * 1024
_HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")
_PROCESS_SLOT = threading.BoundedSemaphore(1)
_PRIVACY = (
    "Photos are uploaded to this server for processing in memory. "
    "The application does not save uploaded photos or generated cutouts. "
    "Download your result before closing the page."
)


def _origin(value, *, public):
    """Validate a literal origin, never a URL containing a path or credentials."""
    try:
        parsed = urlsplit(value)
        port = parsed.port
        host = parsed.hostname
        if (not value.isascii() or any(c.isspace() for c in value)
                or parsed.scheme != ("https" if public else "http")
                or not host or parsed.username is not None or parsed.password is not None
                or parsed.path or parsed.query or parsed.fragment
                or "?" in value or "#" in value or "\\" in value or parsed.netloc.endswith(":")
                or (port is not None and not 1 <= port <= 65535)):
            raise ValueError
        try:
            ipaddress.ip_address(host)
        except ValueError:
            if len(host) > 253 or not all(_HOST_LABEL.fullmatch(label) for label in host.split(".")):
                raise ValueError from None
        authority = f"[{host}]" if ":" in host else host
        if port is not None and port != (443 if public else 80):
            authority += f":{port}"
        return f"{parsed.scheme}://{authority}", host, authority
    except (TypeError, ValueError, AttributeError) as exc:
        raise ValueError("CUTOUT_PUBLIC_ORIGIN must be one HTTPS origin without a path, credentials, query, or fragment.") from exc


def _flag(environ, name):
    value = environ.get(name, "0")
    if value not in ("0", "1"):
        raise ValueError(f"{name} must be 0 or 1.")
    return value == "1"


def _port(environ):
    value = environ.get("PORT", "8766")
    if not value.isascii() or not value.isdecimal() or not 1 <= int(value) <= 65535:
        raise ValueError("PORT must be an integer from 1 through 65535.")
    return int(value)


def waitress_options(app, environ=None):
    """Keep bounded request and generated-image buffers out of temp files."""
    environ = os.environ if environ is None else environ
    return dict(
        host=environ.get("CUTOUT_BIND_HOST", "0.0.0.0" if app.config["PUBLIC_MODE"] else "127.0.0.1"),
        port=app.config["LISTEN_PORT"],
        threads=4,
        connection_limit=16,
        backlog=32,
        channel_timeout=60,
        cleanup_interval=5,
        recv_bytes=8192,
        max_request_header_size=16 * 1024,
        # Waitress rejects >= this value; the app permits exactly MAX_BYTES.
        max_request_body_size=MAX_BYTES + 1,
        # Chunked input is checked after each socket read. Keep that possible
        # final read in memory too, including an over-limit rejected request.
        inbuf_overflow=MAX_BYTES + 16 * 1024,
        outbuf_overflow=MAX_OUTPUT_BYTES + 16 * 1024,
        outbuf_high_watermark=1024 * 1024,
        channel_request_lookahead=0,
        clear_untrusted_proxy_headers=True,
        expose_tracebacks=False,
        log_socket_errors=False,
        ident="Cutout",
    )


def create_app(environ=None):
    environ = os.environ if environ is None else environ
    port = _port(environ)
    public = bool(environ.get("CUTOUT_PUBLIC_ORIGIN"))
    origin, hostname, authority = _origin(
        environ.get("CUTOUT_PUBLIC_ORIGIN") or f"http://127.0.0.1:{port}", public=public,
    )
    indexing = _flag(environ, "CUTOUT_INDEXING")
    if indexing and not public:
        raise ValueError("CUTOUT_INDEXING=1 requires CUTOUT_PUBLIC_ORIGIN.")
    detail = _flag(environ, "CUTOUT_ENABLE_DETAIL")
    app = Flask(__name__, static_folder=None)
    app.url_map.redirect_defaults = False
    app.config.update(
        DEBUG=False, TESTING=False, MAX_CONTENT_LENGTH=MAX_BYTES,
        MAX_FORM_MEMORY_SIZE=0, MAX_FORM_PARTS=0, TRUSTED_HOSTS=[hostname],
        PUBLIC_MODE=public, PUBLIC_ORIGIN=origin, INDEXING=indexing,
        DETAIL_ENABLED=detail, LISTEN_PORT=port,
    )
    # One slot per process, shared even if a WSGI loader creates multiple apps.
    app.extensions["cutout_slot"] = _PROCESS_SLOT
    required_models = ("fast", "detail") if detail else ("fast",)
    verified = True
    try:
        for model in required_models:
            verify_model(MODELS[model].path, MODELS[model])
    except (OSError, ValueError):
        verified = False

    def error(status, message):
        return jsonify(error=message), status

    @app.before_request
    def validate_request():
        # Flask's TRUSTED_HOSTS validates the hostname. Also check the exact
        # authority, because it does not constrain the port or require Host.
        host = request.environ.get("HTTP_HOST", "").lower()
        permitted = {authority}
        if public and authority in {hostname, f"[{hostname}]"}:
            permitted.add(f"{authority}:443")
        if host not in permitted:
            return error(400, "Unrecognized request host.")
        if request.method == "POST":
            if (request.headers.get("Origin") != origin
                    or request.headers.get("Sec-Fetch-Site") == "cross-site"):
                return error(403, "Submit images from this editor's own address.")
        return None

    @app.after_request
    def response_headers(response):
        if request.method in ("GET", "HEAD") and not response.direct_passthrough:
            body, encoding = encode_text(response.get_data(), response.content_type, request.headers.get("Accept-Encoding", ""))
            response.vary.add("Accept-Encoding")
            if encoding:
                response.set_data(body)
                response.headers["Content-Encoding"] = encoding
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["Cache-Control"] = "no-store"
        if public:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        if not indexing or request.path.startswith(("/api/", "/healthz")) or response.status_code >= 400:
            response.headers["X-Robots-Tag"] = "noindex, nofollow"
        return response

    @app.errorhandler(RequestError)
    def request_error(exc):
        return error(exc.status, str(exc))

    @app.errorhandler(HTTPException)
    def http_error(exc):
        if exc.code == 405 and request.path.startswith("/api/") and request.path != "/api/cutout":
            return error(404, "Unknown endpoint.")
        if exc.code == 404 and not request.path.startswith("/api/"):
            page = STATIC / "404.html"
            if page.is_file():
                return Response(hosted_html(page.read_text(encoding="utf-8")), status=404, mimetype="text/html")
        messages = {400: "Invalid request.", 404: "File not found.", 405: "Method not allowed.",
                    411: "Include the image byte length.", 413: "Choose an image of 20 MiB or less."}
        return error(exc.code or 500, messages.get(exc.code, "Request failed."))

    def hosted_html(text, canonical_path=None):
        replacements = {
            "Runs on your computer": "Processed on this server",
            "installed on this computer": "installed on this server",
            "Local background remover": "Background remover",
            "photo background locally": "photo background on this server",
            "local background removal": "server background removal",
            "4.6 MB of local model files": "4.6 MB model installed on this server",
            "Local image workspace": "Server image workspace",
            "Processing runs on the computer hosting this workspace.": _PRIVACY,
            "Fine detail uses a larger model": "Fine detail, when enabled on this server, uses a larger model",
        }
        for before, after in replacements.items():
            text = text.replace(before, after)
        text = text.replace('<p class="privacy-note">Processed on this server</p>',
                            f'<p class="privacy-note">Processed on this server. {_PRIVACY}</p>')
        if not detail:
            text = text.replace('<option value="detail">Fine detail</option>',
                                '<option value="detail" disabled>Fine detail (unavailable)</option>')
            text = text.replace("For difficult edges such as hair or foliage, try BiRefNet Lite.",
                                "Fine detail is not enabled on this server. When available, BiRefNet Lite can help with hair or foliage.")
        if "guide-end" in text:
            text = text.replace('<section class="guide-end">',
                                f'<section class="guide-inspection"><div><h2>Photo processing</h2></div><div><p>{_PRIVACY}</p></div></section><section class="guide-end">')
        if canonical_path is not None:
            text = re.sub(r'<link\s+[^>]*rel=["\']canonical["\'][^>]*>\s*', "", text, flags=re.I)
            canonical = html.escape(origin + canonical_path, quote=True)
            text = text.replace("</head>", f'<link rel="canonical" href="{canonical}">\n</head>', 1)
        return text

    @app.get("/healthz")
    def health():
        # Model digests are checked once at process start. This does not claim
        # that inference has run or that the machine has sufficient free RAM.
        return jsonify(status="ok" if verified else "unavailable",
                       model_files="verified" if verified else "missing_or_invalid",
                       models=list(required_models), inference="not_checked"), 200 if verified else 503

    @app.get("/robots.txt")
    def robots():
        policy = "Allow: /\nDisallow: /api/\nDisallow: /healthz" if indexing else "Disallow: /"
        return Response(f"User-agent: *\n{policy}\nSitemap: {origin}/sitemap.xml\n", mimetype="text/plain")

    @app.get("/sitemap.xml")
    def sitemap():
        escaped = html.escape(origin, quote=True)
        return Response('<?xml version="1.0" encoding="UTF-8"?>'
                        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                        f'<url><loc>{escaped}/</loc></url>'
                        f'<url><loc>{escaped}/guide.html</loc></url></urlset>', mimetype="application/xml")

    @app.post("/api/cutout")
    def cutout():
        if set(request.args) - {"refine", "model"}:
            return error(400, "Use only refine and model options.")
        refine = request.args.getlist("refine") or ["1"]
        model = request.args.getlist("model") or ["fast"]
        if refine not in (["0"], ["1"]):
            return error(400, "Use refine=1 or refine=0.")
        if model not in (["fast"], ["detail"]):
            return error(400, "Use model=fast or model=detail.")
        if model == ["detail"] and not detail:
            return error(503, "Fine detail is unavailable on this server.")
        length_header = request.environ.get("CONTENT_LENGTH", "")
        if not length_header:
            return error(411, "Include the image byte length.")
        if (not length_header.isascii() or not length_header.isdecimal() or len(length_header) > 12
                or request.headers.get("Transfer-Encoding")):
            return error(400, "Invalid upload length.")
        length = int(length_header)
        if length == 0:
            return error(400, "The uploaded file is empty.")
        if length > MAX_BYTES:
            return error(413, "Choose an image of 20 MiB or less.")
        if request.mimetype not in {"image/png", "image/jpeg", "image/webp", "application/octet-stream"}:
            return error(415, "Upload raw PNG, JPEG, or WebP bytes.")
        slot = app.extensions["cutout_slot"]
        if not slot.acquire(blocking=False):
            response = jsonify(error="The engine is working on another image. Try again in a moment.")
            response.status_code = 429
            response.headers["Retry-After"] = "5"
            return response
        try:
            body = request.get_data(cache=False, parse_form_data=False)
            if len(body) != length:
                return error(400, "The upload ended before all bytes arrived.")
            with decode_image(body) as source, remove_background(source, refine=refine == ["1"], model=model[0]) as result:
                output = encode_png(result)
                if len(output) > MAX_OUTPUT_BYTES:
                    return error(500, "The generated image exceeded the output limit.")
            response = Response(output, mimetype="image/png")
            response.headers["Content-Disposition"] = 'inline; filename="cutout.png"'
            return response
        except RequestError as exc:
            return error(exc.status, str(exc))
        except HTTPException:
            raise
        except EngineUnavailable:
            return error(503, "The selected model is unavailable on this server.")
        except Exception as exc:
            # Exception messages, tracebacks and request data can contain photo
            # contents or operator secrets. Log only the exception class.
            app.logger.error("Cutout processing failed (%s).", type(exc).__name__)
            return error(500, "Processing failed. Try a smaller image or another photo.")
        finally:
            slot.release()

    @app.get("/", defaults={"path": "index.html"})
    @app.get("/<path:path>")
    def static_file(path):
        from flask import abort
        if path.startswith("api/"):
            abort(404)
        try:
            candidate = (STATIC / path).resolve()
            if not candidate.is_relative_to(STATIC) or not candidate.is_file():
                abort(404)
            body = candidate.read_bytes()
        except (OSError, ValueError):
            abort(404)
        mime = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        if candidate.suffix.lower() == ".html":
            canonical_path = "/" if path == "index.html" else "/guide.html" if path == "guide.html" else None
            body = hosted_html(body.decode("utf-8"), canonical_path).encode("utf-8")
        elif path == "studio.js":
            body = body.replace(b"The local server could not be reached. Check that it is running and try again.",
                                b"The server could not be reached. Check your connection and try again.")
            body = body.replace(b"installed on this computer", b"installed on this server")
        return Response(body, mimetype=mime)

    return app


def main():
    from waitress import serve
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    app = create_app()
    logging.info("Starting Cutout; indexing %s.", "enabled" if app.config["INDEXING"] else "disabled")
    serve(app, **waitress_options(app))


if __name__ == "__main__":
    main()
