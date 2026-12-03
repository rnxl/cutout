"""Exercise full-model edge color recovery on known foreground composites."""

import unittest

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from engine import remove_background


class EdgeColorTest(unittest.TestCase):
    def test_recomposite(self):
        size = (800, 600)
        large = Image.new("L", (size[0] * 2, size[1] * 2))
        ImageDraw.Draw(large).ellipse((280, 160, 1320, 1050), fill=255)
        coverage = large.resize(size, Image.Resampling.LANCZOS)
        foreground = Image.new("RGB", size, (170, 61, 23))
        background = Image.new("RGB", size, (202, 220, 198))
        for blur in (0, 2):
            with self.subTest(blur=blur):
                truth = coverage.filter(ImageFilter.GaussianBlur(blur))
                photo = Image.composite(foreground, background, truth)
                result = remove_background(photo)
                matte = result.getchannel("A")
                truth_array = np.asarray(truth)
                edge = (truth_array > 0) & (truth_array < 255)
                interior = (truth_array == 255) & (np.asarray(matte) >= 250)
                self.assertTrue(interior.any())
                original_rgb = np.asarray(photo)
                result_rgb = np.asarray(result.convert("RGB"))
                np.testing.assert_array_equal(result_rgb[interior], original_rgb[interior])

                for color in ((0, 0, 0), (40, 152, 218)):
                    replacement = Image.new("RGB", size, color)
                    ideal = Image.composite(foreground, replacement, truth)
                    prior = Image.composite(photo, replacement, matte)
                    current = Image.composite(result.convert("RGB"), replacement, matte)

                    def edge_error(render):
                        return float(np.asarray(ImageChops.difference(render, ideal))[edge].mean())

                    before, after = edge_error(prior), edge_error(current)
                    print(f"blur={blur} background={color} edge RGB MAE {before:.3f} -> {after:.3f}")
                    self.assertLess(after, before)

                photo.putalpha(truth)
                existing_alpha = remove_background(photo)
                self.assertEqual(existing_alpha.convert("RGB").tobytes(), photo.convert("RGB").tobytes())
                self.assertIsNone(ImageChops.subtract(existing_alpha.getchannel("A"), truth).getbbox())


if __name__ == "__main__":
    unittest.main()
