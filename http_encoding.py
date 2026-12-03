"""Negotiate compression for public text assets without caching image uploads."""

import gzip


def encode_text(body, content_type, accept_encoding):
    """Return a gzip body only when the client accepts it and it saves bytes."""
    mime = content_type.split(";", 1)[0].strip().lower()
    if len(body) < 1024 or not (mime.startswith("text/") or mime in {
        "application/javascript", "application/json", "application/xml", "image/svg+xml",
    }):
        return body, None
    qualities = {}
    for item in accept_encoding.lower().split(","):
        parts = item.strip().split(";")
        quality = 1.0
        for parameter in parts[1:]:
            name, _, value = parameter.strip().partition("=")
            if name == "q":
                try:
                    quality = float(value)
                    if not 0 <= quality <= 1:
                        quality = 0
                except ValueError:
                    quality = 0
        qualities[parts[0].strip()] = quality
    if qualities.get("gzip", qualities.get("*", 0)) <= 0:
        return body, None
    compressed = gzip.compress(body, compresslevel=5, mtime=0)
    return (compressed, "gzip") if len(compressed) + 64 < len(body) else (body, None)
