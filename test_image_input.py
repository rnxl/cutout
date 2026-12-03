import unittest
from io import BytesIO
from struct import pack, unpack_from

from PIL import Image, ImageCms

from image_input import working_rgba


def swapped_primaries_profile():
    """Make a valid RGB matrix profile whose red and blue primaries are swapped."""
    profile = bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    count = unpack_from(">I", profile, 128)[0]
    tags = {}
    for index in range(count):
        tag, offset, size = unpack_from(">4sII", profile, 132 + 12 * index)
        tags[tag] = slice(offset, offset + size)
    red, blue = tags[b"rXYZ"], tags[b"bXYZ"]
    profile[red], profile[blue] = profile[blue], profile[red]
    return bytes(profile)


class WorkingRGBATests(unittest.TestCase):
    def test_gray16_png_transparency_uses_original_sample_precision(self):
        levels = [0, 255, 1024, 32767, 32768, 32769, 65535]
        im = Image.frombytes("I;16", (len(levels), 1), pack("<7H", *levels))
        data = BytesIO()
        im.save(data, "PNG", transparency=32768)
        data.seek(0)
        with Image.open(data) as source:
            result = working_rgba(source)
        expected = [(g, g, g, a) for g, a in (
            (0, 255), (1, 255), (4, 255), (127, 255), (128, 0), (128, 255), (255, 255)
        )]
        self.assertEqual([result.getpixel((x, 0)) for x in range(len(levels))], expected)
        self.assertEqual(result.info, {})

    def test_tagged_rgb_pixels_are_converted_and_alpha_is_preserved(self):
        image = Image.new("RGBA", (1, 1), (255, 0, 0, 107))
        data = BytesIO()
        image.save(data, "PNG", icc_profile=swapped_primaries_profile())
        data.seek(0)
        with Image.open(data) as source:
            result = working_rgba(source)
        r, g, b, a = result.getpixel((0, 0))
        self.assertLessEqual(max(r, g), 3)
        self.assertGreaterEqual(b, 252)
        self.assertEqual(a, 107)
        self.assertEqual(result.info, {})

    def test_unreadable_cmyk_profile_falls_back_to_display_colors(self):
        data = BytesIO()
        Image.new("CMYK", (2, 2), (15, 100, 140, 35)).save(
            data, "JPEG", icc_profile=b"unreadable source profile"
        )
        data.seek(0)
        with Image.open(data) as source:
            expected = source.convert("RGBA").getpixel((0, 0))
            result = working_rgba(source)
        self.assertEqual(result.getpixel((0, 0)), expected)
        exported = BytesIO()
        result.save(exported, "PNG")
        exported.seek(0)
        with Image.open(exported) as check:
            self.assertNotIn("icc_profile", check.info)


if __name__ == "__main__":
    unittest.main()
