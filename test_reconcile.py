"""Check restored opacity and color at the reconciliation boundaries."""

import unittest
from unittest.mock import patch

from PIL import Image, ImageChops, ImageDraw

import engine
from reconcile import reconcile


class RestorationTest(unittest.TestCase):
    def setUp(self):
        self.fast = Image.new("L", (192, 160))
        ImageDraw.Draw(self.fast).rectangle((30, 20, 160, 140), fill=255)
        self.detail = self.fast.copy()
        self.photo = Image.composite(Image.new("RGB", self.fast.size, (201, 74, 36)),
                                     Image.new("RGB", self.fast.size, (26, 120, 218)), self.fast)
        pen = ImageDraw.Draw(self.detail)
        pen.rectangle((30, 48, 45, 72), fill=0)   # Exterior notch with foreground-colored pixels.
        pen.rectangle((75, 60, 90, 80), fill=0)   # Enclosed hole.
        pen.rectangle((115, 20, 132, 39), fill=0)
        ImageDraw.Draw(self.photo).rectangle((115, 20, 132, 39), fill=(26, 120, 218))

    def test_supported_external_material_only(self):
        mask, components = reconcile(self.photo, self.fast, self.detail)
        self.assertEqual(components, 1)
        self.assertEqual(mask.getpixel((40, 60)), 255)
        self.assertEqual(mask.getpixel((80, 70)), 0)
        self.assertEqual(mask.getpixel((122, 30)), 0)
        self.assertIsNone(ImageChops.subtract(self.detail, mask).getbbox())

    def test_added_color_follows_added_coverage(self):
        original = Image.new("RGBA", (3, 1), (200, 0, 0, 255))
        compact = Image.new("RGB", (3, 1), (0, 0, 200))
        prior = Image.frombytes("L", (3, 1), bytes((0, 64, 180)))
        final = Image.frombytes("L", (3, 1), bytes((255, 128, 180)))
        engine._restore_colors(original, compact, prior, final)
        self.assertEqual(original.getpixel((0, 0)), (0, 0, 200, 255))
        self.assertEqual(original.getpixel((1, 0)), (100, 0, 100, 255))
        self.assertEqual(original.getpixel((2, 0)), (200, 0, 0, 255))

    def test_source_alpha_and_raw_detail(self):
        source = self.photo.copy()
        alpha = Image.new("L", source.size, 180)
        source.putalpha(alpha)
        with (patch.object(engine, "_get_session"),
              patch.object(engine, "_segment", side_effect=[self.detail,self.fast])):
            result = engine.remove_background(source, model="detail")
        self.assertEqual(result.convert("RGB").tobytes(), source.convert("RGB").tobytes())
        self.assertEqual(result.getpixel((40, 60))[3], 180)
        self.assertIsNone(ImageChops.subtract(result.getchannel("A"),alpha).getbbox())
        with (patch.object(engine, "_get_session") as sessions,
              patch.object(engine, "_segment", return_value=self.detail)):
            raw = engine.remove_background(source, model="detail", refine=False)
        sessions.assert_called_once_with("detail")
        self.assertEqual(raw.getchannel("A").tobytes(),ImageChops.multiply(self.detail,alpha).tobytes())


if __name__ == "__main__":
    unittest.main()
