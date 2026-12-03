"""Encode a cutout without carrying colors from fully removed pixels."""

import io


def encode_png(image):
    """Clear invisible RGB in the owned RGBA result, preserving all visible pixels."""
    if image.mode != "RGBA":
        raise ValueError("Cutout export requires RGBA pixels.")
    with image.getchannel("A") as alpha, alpha.point([255] + [0] * 255) as removed:
        image.paste((0, 0, 0, 0), (0, 0), removed)
    output = io.BytesIO()
    image.save(output, format="PNG", compress_level=4, pnginfo=None)
    return output.getvalue()
