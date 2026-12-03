"""Normalize decoded photos into untagged, straight-alpha sRGB pixels."""

from io import BytesIO

from PIL import Image, ImageCms


_SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
_SRGB_BYTES = _SRGB.tobytes()
_GRAY16_TO_BYTE = bytes((level + 128) // 257 for level in range(65536))


def _gray16_channels(image):
    # Compare the transparency key before quantizing. Adjacent 16-bit values
    # can map to the same display gray while only one is transparent.
    full = image.convert("I")
    gray = full.point(_GRAY16_TO_BYTE, "L")
    key = image.info.get("transparency")
    alpha = None
    if isinstance(key, int) and 0 <= key <= 65535:
        lookup = bytearray(b"\xff" * 65536)
        lookup[key] = 0
        alpha = full.point(lookup, "L")
    return gray, alpha


def working_rgba(image: Image.Image) -> Image.Image:
    """Convert source color to sRGB, retain pixel opacity, and discard metadata."""
    if image.mode.startswith("I;16"):
        color, alpha = _gray16_channels(image)
        rgba = color.convert("RGBA")
        if alpha is not None:
            rgba.putalpha(alpha)
    else:
        rgba = image.convert("RGBA")
        color = image

    profile = image.info.get("icc_profile")
    if profile and not (color.mode in ("RGB", "RGBA", "P") and profile == _SRGB_BYTES):
        if color.mode in ("L", "LA", "1"):
            source = color.convert("L")
        elif color.mode == "CMYK":
            source = color
        else:
            source = rgba.convert("RGB")
        try:
            tagged = ImageCms.ImageCmsProfile(BytesIO(profile))
            converted = ImageCms.profileToProfile(source, tagged, _SRGB, outputMode="RGB")
        except (ImageCms.PyCMSError, OSError, ValueError, TypeError):
            # Keep the decoder's display colors for a malformed or mismatched profile.
            pass
        else:
            converted.putalpha(rgba.getchannel("A"))
            rgba = converted

    # All output channels now describe RGB. Original CMYK/gray profiles,
    # EXIF orientation and PNG transparency keys do not describe this buffer.
    rgba.info.clear()
    return rgba
