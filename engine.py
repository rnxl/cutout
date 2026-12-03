"""CPU subject segmentation with optional source-resolution color matting."""

import os
from threading import Lock

from PIL import Image, ImageChops

from image_input import working_rgba
from setup_model import MODELS, verify_model


class EngineUnavailable(RuntimeError):
    """The segmentation runtime or its verified weights are unavailable."""


try:
    import numpy as np
    import onnxruntime as ort
    from reconcile import reconcile
except (ImportError, OSError) as error:
    _import_error = error
else:
    _import_error = None

_session = None
_active_model = None
_engine_lock = Lock()


def _get_session(model="fast", *, auxiliary=False):
    global _session, _active_model
    if _import_error is not None:
        raise EngineUnavailable("Install the engine dependencies from requirements.txt.") from _import_error
    if auxiliary or _session is None or _active_model != model:
        spec = MODELS[model]
        try:
            verify_model(spec.path, spec)
        except (OSError, ValueError) as error:
            raise EngineUnavailable(
                f"Run python setup_model.py --model {model} to install the verified {spec.name} weights."
            ) from error
        # Requests run under _engine_lock. Release the previous session's arena
        # before allocating a new model's graph and activation buffers.
        if not auxiliary:
            _session = None
            _active_model = None
        options = ort.SessionOptions()
        options.intra_op_num_threads = min(4, os.cpu_count() or 1)
        options.inter_op_num_threads = 1
        if model == "detail" or auxiliary:
            # Retaining the large transformer's intermediate buffers between
            # stages roughly doubles peak working set on the measured CPU host.
            options.enable_cpu_mem_arena = False
            options.enable_mem_pattern = False
        try:
            loaded = ort.InferenceSession(
                str(spec.path), sess_options=options, providers=["CPUExecutionProvider"]
            )
        except Exception as error:
            raise EngineUnavailable(f"ONNX Runtime could not load {spec.name}.") from error
        if auxiliary:
            return loaded
        _session = loaded
        _active_model = model
    return _session


def _segment(rgb, session, model="fast"):
    if model == "detail":
        resized = rgb.resize((1024, 1024), Image.Resampling.BILINEAR)
    else:
        resized = rgb.resize((320, 320), Image.Resampling.LANCZOS)
    pixels = np.asarray(resized, dtype=np.float32)
    pixels /= 255.0 if model == "detail" else max(float(pixels.max()), 1.0)
    pixels -= (0.485, 0.456, 0.406)
    pixels /= (0.229, 0.224, 0.225)
    tensor = np.ascontiguousarray(pixels.transpose(2, 0, 1)[None])
    try:
        prediction = session.run(
            [session.get_outputs()[0].name], {session.get_inputs()[0].name: tensor}
        )[0][0, 0]
    except Exception as error:
        raise EngineUnavailable(f"{MODELS[model].name} inference failed.") from error
    if model == "detail":
        prediction = 1.0 / (1.0 + np.exp(-np.clip(prediction, -80, 80)))
    low, high = float(prediction.min()), float(prediction.max())
    if not np.isfinite(low) or not np.isfinite(high):
        raise EngineUnavailable(f"{MODELS[model].name} returned an invalid mask.")
    if high - low > 1e-6:
        prediction = (prediction - low) / (high - low)
    mask = Image.fromarray(np.rint(np.clip(prediction, 0, 1) * 255).astype(np.uint8))
    return mask.resize(rgb.size, Image.Resampling.LANCZOS)


def _refine_tile(rgb, mask, interior, radius, recover_color):
    # Estimate the two endpoint colors from nearby high-confidence samples.
    # Integral images give every output pixel its own clipped neighborhood.
    x, y, width, height = interior
    rx, ry = radius
    rows = np.arange(y, y + height)[:, None]
    cols = np.arange(x, x + width)
    top = np.maximum(rows - ry, 0)
    left = np.maximum(cols - rx, 0)
    bottom = np.minimum(rows + ry + 1, mask.shape[0])
    right = np.minimum(cols + rx + 1, mask.shape[1])

    def local_sum(values):
        # A tile including its halo is at most 512 x 512. Its maximum RGB
        # sum is 512 * 512 * 255, so uint32 preserves exact integer sums while
        # halving the integral-image memory traffic compared with float64.
        integral = np.zeros((mask.shape[0] + 1, mask.shape[1] + 1), dtype=np.uint32)
        area = integral[1:, 1:]
        np.cumsum(values, axis=0, dtype=np.uint32, out=area)
        np.cumsum(area, axis=1, dtype=np.uint32, out=area)
        return (integral[bottom, right] - integral[top, right]
                - integral[bottom, left] + integral[top, left]).astype(np.float32)

    fg = mask >= 240
    bg = mask <= 15
    fg_count, bg_count = local_sum(fg), local_sum(bg)
    fg_denom, bg_denom = np.maximum(fg_count, 1), np.maximum(bg_count, 1)
    f_color = np.stack([local_sum(c * fg) / fg_denom for c in rgb.transpose(2, 0, 1)], axis=-1)
    b_color = np.stack([local_sum(c * bg) / bg_denom for c in rgb.transpose(2, 0, 1)], axis=-1)
    source_rgb = rgb[y:y + height, x:x + width]
    sample = source_rgb - b_color
    direction = f_color - b_color
    contrast = np.sum(direction * direction, axis=2)
    alpha = np.clip(np.sum(sample * direction, axis=2) / np.maximum(contrast, 1), 0, 1)

    # Texture, similar colors or sparse support make the projection ambiguous.
    # Keep the semantic prediction where the local two-color model fits poorly.
    residual = sample - alpha[:, :, None] * direction
    mismatch = np.sum(residual * residual, axis=2)
    support = np.minimum(fg_count, bg_count)
    window_area = (bottom - top) * (right - left)
    weight = np.clip(support / np.maximum(3, 0.025 * window_area), 0, 1)
    weight *= contrast / (contrast + 750)
    weight *= 1 / (1 + mismatch / 500)
    prior = mask[y:y + height, x:x + width]
    matte = np.clip(np.rint(prior + weight * (255 * alpha - prior)), 0, 255).astype(np.uint8)
    if not recover_color:
        return matte, None

    # For a mixed pixel C = aF + (1-a)B, adding (1-a)(F-B) recovers F.
    # This avoids amplifying noise by dividing by a nearly transparent alpha.
    fractional = (matte > 2) & (matte < 250)
    confidence = np.clip((weight - 0.4) / 0.6, 0, 1)
    amount = fractional * confidence * (1 - matte.astype(np.float32) / 255)
    recovered = np.clip(np.rint(source_rgb + amount[:, :, None] * direction), 0, 255)
    return matte, recovered.astype(np.uint8)


def _refine_mask(rgb, coarse, foreground):
    # Both the model distortion and the refinement window scale per axis.
    rx, ry = (max(3, min(64, round(length / 60))) for length in rgb.size)
    result = coarse.copy()
    for y in range(0, rgb.height, 384):
        for x in range(0, rgb.width, 384):
            x2, y2 = min(x + 384, rgb.width), min(y + 384, rgb.height)
            left, top = max(x - rx, 0), max(y - ry, 0)
            box = (left, top, min(x2 + rx, rgb.width), min(y2 + ry, rgb.height))
            mask = np.asarray(coarse.crop(box))
            if mask.min() > 15 or mask.max() < 240:
                continue
            matte, color = _refine_tile(
                np.asarray(rgb.crop(box)), mask, (x - left, y - top, x2 - x, y2 - y),
                (rx, ry), foreground is not None,
            )
            result.paste(Image.fromarray(matte), (x, y))
            if color is not None:
                foreground.paste(Image.fromarray(color), (x, y))
    return result


def _restore_colors(foreground, compact_colors, detail, merged):
    # Preserve the existing premultiplied foreground contribution. Only the
    # newly restored opacity receives the compact model's foreground color.
    gain = ImageChops.subtract(merged, detail)
    bounds = gain.getbbox()
    if bounds is None:
        return
    left, top, right, bottom = bounds
    for y in range(top, bottom, 384):
        for x in range(left, right, 384):
            box = (x, y, min(x + 384, right), min(y + 384, bottom))
            delta = np.asarray(gain.crop(box), dtype=np.uint16)
            if not delta.any():
                continue
            coverage = np.asarray(merged.crop(box), dtype=np.uint16)
            weight = (255 * delta + coverage // 2) // np.maximum(coverage, 1)
            foreground.paste(compact_colors.crop(box), box, Image.fromarray(weight.astype(np.uint8)))


def _restore_missing_regions(rgb, foreground, detail):
    # The compact auxiliary session is released immediately after inference.
    # The expensive primary detail session stays warm between requests.
    coarse = _segment(rgb, _get_session("fast", auxiliary=True))
    compact_colors = rgb.copy() if foreground is not None else None
    compact = _refine_mask(rgb, coarse, compact_colors)
    merged, restored = reconcile(rgb, compact, detail)
    if restored and foreground is not None:
        _restore_colors(foreground, compact_colors, detail, merged)
    return merged


def remove_background(image: Image.Image, *, refine: bool = True, model: str = "fast") -> Image.Image:
    """Return straight RGBA with foreground opacity capped by the source alpha."""
    if model not in MODELS:
        raise ValueError("Choose the fast or detail segmentation model.")
    with _engine_lock:
        rgba = working_rgba(image)
        source_alpha = rgba.getchannel("A")
        lowest, highest = source_alpha.getextrema()
        if highest == 0:
            return rgba
        session = _get_session(model)
        if lowest == 255:
            rgb = rgba.convert("RGB")
        else:
            # Hidden RGB in transparent pixels must not influence segmentation.
            rgb = Image.new("RGB", rgba.size, (127, 127, 127))
            rgb.paste(rgba, mask=source_alpha)
        mask = _segment(rgb, session, model)
        if refine:
            foreground = rgba if lowest == 255 else None
            mask = _refine_mask(rgb, mask, foreground)
            if model == "detail":
                mask = _restore_missing_regions(rgb, foreground, mask)
        rgba.putalpha(mask if lowest == 255 else ImageChops.multiply(source_alpha, mask))
        return rgba
