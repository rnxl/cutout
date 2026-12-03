import io
import unittest

from PIL import Image

from export_png import encode_png


class ExportPNGTests(unittest.TestCase):
    def test_only_fully_removed_rgb_is_cleared(self):
        source = Image.new("RGBA", (4, 1))
        source.putdata([(211, 52, 93, 0), (98, 77, 24, 1), (13, 29, 84, 128), (123, 45, 67, 255)])
        output = Image.open(io.BytesIO(encode_png(source.copy())))
        self.assertEqual(output.mode, "RGBA")
        self.assertEqual(list(output.getdata()), [(0, 0, 0, 0), (98, 77, 24, 1), (13, 29, 84, 128), (123, 45, 67, 255)])
        self.assertEqual(output.getchannel("A").tobytes(), source.getchannel("A").tobytes())
        for color in ("white", "black", "#2879da"):
            backdrop = Image.new("RGBA", source.size, color)
            self.assertEqual(Image.alpha_composite(backdrop, source).tobytes(), Image.alpha_composite(backdrop, output).tobytes())

    def test_transparent_image_contains_no_hidden_picture(self):
        source = Image.new("RGBA", (17, 9), (123, 54, 222, 0))
        with Image.open(io.BytesIO(encode_png(source))) as output:
            self.assertEqual(output.size, (17, 9))
            self.assertEqual(output.tobytes(), bytes(17 * 9 * 4))
