"""Restore externally connected, thick Fast-only regions backed by subject color."""

from collections import deque
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops, ImageOps


def _parts(mask):
    pending = mask.copy()
    height, width = pending.shape
    for sy, sx in zip(*np.where(mask)):
        if not pending[sy, sx]:
            continue
        pending[sy, sx] = False
        queue = deque([(sy, sx)])
        coords = []
        while queue:
            y, x = queue.pop()
            coords.append((y, x))
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < height and 0 <= nx < width and pending[ny, nx]:
                    queue.append((ny, nx))
                    pending[ny, nx] = False
        yield np.asarray(coords)


def _pixels(mask):
    return Image.fromarray(mask.astype(np.uint8) * 255)


def _palette_distances(samples, colors):
    # Deterministic samples cap runtime while retaining locally common colors.
    a = samples[np.linspace(0, len(samples) - 1, min(128, len(samples)), dtype=int)]
    b = colors[np.linspace(0, len(colors) - 1, min(512, len(colors)), dtype=int)]
    dist = np.sum((a[:, None].astype(np.float32) - b[None].astype(np.float32)) ** 2, axis=2)
    return np.partition(dist, 2, axis=1)[:, :3].mean(axis=1)


def reconcile(image, fast, detail):
    scale = min(1.0, 256 / max(detail.size))
    size = tuple(max(1, round(n * scale)) for n in detail.size)
    rgb = np.asarray(image.convert("RGB").resize(size, Image.Resampling.BOX))
    f = np.asarray(fast.resize(size, Image.Resampling.BOX))
    d = np.asarray(detail.resize(size, Image.Resampling.BOX))
    binary_f, binary_d = f >= 128, d >= 128
    iou = np.count_nonzero(binary_f & binary_d) / max(1, np.count_nonzero(binary_f | binary_d))
    if iou < 0.86:
        return detail.copy(), 0

    # Keep enclosed holes intact. The padded background reaches every image edge.
    free = ImageOps.expand(_pixels(~binary_d), border=1, fill=255)
    ImageDraw.floodfill(free, (0, 0), 128)
    exterior = np.asarray(free)[1:-1, 1:-1] == 128
    missing = exterior & (f >= 204) & (d <= 64)
    thick = np.asarray(_pixels(missing).filter(ImageFilter.MinFilter(5))) > 0
    common_fg = (f >= 245) & (d >= 245)
    common_bg = (f <= 10) & (d <= 10)
    accepted = np.zeros_like(missing)
    n = 0
    for coords in _parts(missing):
        y, x = coords.T
        if len(y) < max(24, 0.0015 * d.size) or thick[y, x].sum() < 4:
            continue
        region = np.zeros_like(missing)
        region[y, x] = True
        ring = np.asarray(_pixels(region).filter(ImageFilter.MaxFilter(17))) > 0
        fg = rgb[ring & common_fg]
        if len(fg) < 12:
            continue
        bg = rgb[ring & common_bg]
        if len(bg) < 12:
            bg = rgb[common_bg]
        if len(bg) < 3:
            continue
        colors = rgb[region & thick]
        fd = _palette_distances(colors, fg)
        bd = _palette_distances(colors, bg)
        if np.mean(fd < 0.8 * bd) < 0.65:
            continue
        accepted |= region
        n += 1
    if n == 0:
        return detail.copy(), 0
    # Blend only around accepted components. Preserve the stronger detailed
    # contour everywhere else and never lower an existing fractional alpha.
    selection = _pixels(accepted).filter(ImageFilter.MaxFilter(7))
    selector = selection.resize(detail.size, Image.Resampling.BILINEAR)
    return Image.composite(ImageChops.lighter(fast, detail), detail, selector), n
