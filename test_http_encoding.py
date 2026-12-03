import gzip
import unittest

from http_encoding import encode_text


class EncodingTests(unittest.TestCase):
    def test_quality_negotiation_and_lossless_round_trip(self):
        source = (b"Cutout Bench text assets. " * 500)
        for accepted in ("gzip", "br, gzip;q=0.8", "*;q=1", "GZip"):
            with self.subTest(accepted=accepted):
                body, encoding = encode_text(source, "text/css; charset=utf-8", accepted)
                self.assertEqual(encoding, "gzip")
                self.assertLess(len(body), len(source))
                self.assertEqual(gzip.decompress(body), source)
        for rejected in ("", "br", "gzip;q=0", "gzip;q=0,*;q=1", "gzip;q=bad", "gzip;q=nan"):
            with self.subTest(rejected=rejected):
                self.assertEqual(encode_text(source, "text/css", rejected), (source, None))

    def test_binary_and_small_bodies_are_unchanged(self):
        for mime in ("image/png", "image/jpeg", "font/woff2", "application/octet-stream"):
            body = bytes(5000)
            self.assertEqual(encode_text(body, mime, "gzip"), (body, None))
        self.assertEqual(encode_text(b"small", "text/html", "gzip"), (b"small", None))
