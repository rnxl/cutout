"""Compare raw and refined mattes on Rhemann et al.'s public low-res training set."""

import argparse
import csv
import hashlib
import io
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageFilter

from engine import remove_background


INPUT_DIGEST = "78d403b0671424cd6e6a01b5489a4d26e53c40b1b9b98ea33f3ee02a09ccb5db"
ALPHA_DIGEST = "686d560ea2b6e920b97485a34b64c24657b049e751cf97b05c962ebd5f1f7569"


def validate_archive(path, expected_digest):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected_digest:
            raise SystemExit(f"Unexpected SHA-256 for {path}. Use the published low-res training archive.")


NAMES = tuple(f"GT{number:02d}.png" for number in range(1, 28))
BASE_COLUMNS = ["image", "raw_mae", "refined_mae", "raw_boundary_mae", "refined_boundary_mae"]
COMPARISON_COLUMNS = [
    "comparison_mae", "comparison_boundary_mae", "refined_minus_comparison_mae",
    "refined_minus_comparison_boundary_mae", "source_width", "source_height",
    "grid_width", "grid_height", "comparison_sha256",
]


def score(mask, truth, boundary):
    if isinstance(mask, Image.Image):
        mask = np.asarray(mask, dtype=np.float32) / 255
    if mask.shape != truth.shape or boundary.shape != truth.shape:
        raise ValueError("Alpha, ground truth, and boundary must use the same evaluation grid.")
    error = np.abs(mask - truth)
    return float(error.mean()), float(error[boundary].mean())


def comparison_names(directory, allow_partial):
    if not directory.is_dir():
        raise ValueError(f"Comparison directory does not exist: {directory}")
    present = [name for name in NAMES if (directory / name).is_file()]
    if not present:
        raise ValueError(f"No named comparison PNGs found in {directory}. Expected GT01.png through GT27.png.")
    missing = [name for name in NAMES if name not in present]
    if missing and not allow_partial:
        raise ValueError("Missing comparison outputs: " + ", ".join(missing) + ". Use --allow-partial for a subset.")
    return present, missing


def read_comparison(path, original_size):
    data = path.read_bytes()
    with Image.open(io.BytesIO(data)) as image:
        if image.format != "PNG" or not image.has_transparency_data or image.is_animated:
            raise ValueError(f"{path} must be a still PNG with an alpha channel or PNG transparency.")
        width, height = original_size
        out_width, out_height = image.size
        if out_width > width or out_height > height:
            raise ValueError(f"{path}: upscaled comparison canvas {image.size} exceeds {original_size}.")
        # Use the longer source edge to determine scale. Allow one rounded pixel on the shorter edge.
        if abs(out_width * height - out_height * width) > max(width, height):
            raise ValueError(f"{path}: comparison canvas {image.size} differs in aspect from {original_size}. Use uncropped output.")
        alpha = image.convert("RGBA").getchannel("A")
    return alpha, hashlib.sha256(data).hexdigest()


def area_rows(values, rows):
    """Average pixel footprints on one axis, including fractional overlap at both ends."""
    height, width = values.shape
    if rows == height:
        return values
    index, fraction = np.divmod(np.arange(rows + 1, dtype=np.int64) * height, rows)
    integral = np.zeros((height + 1, width), dtype=np.float64)
    np.cumsum(values, axis=0, dtype=np.float64, out=integral[1:])
    edges = integral[index] + values[np.minimum(index, height - 1)] * (fraction / rows)[:, None]
    return np.diff(edges, axis=0) * (rows / height)


def on_grid(mask, size):
    """Align an L-mode native alpha to a same-size or smaller width/height grid."""
    if mask.mode != "L" or min(size) < 1 or size[0] > mask.width or size[1] > mask.height:
        raise ValueError("Expected an 8-bit grayscale mask and a positive, same-size or smaller evaluation grid.")
    values = np.asarray(mask, dtype=np.float32) / 255
    if mask.size == size:
        return values
    reduced = area_rows(area_rows(values, size[1]).T, size[0]).T
    return np.clip(reduced, 0, 1).astype(np.float32)


def boundary_on_grid(truth):
    # All fractional-alpha pixels and a four-pixel neighborhood on the evaluated grid.
    has_foreground = Image.fromarray((truth > 0).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))
    has_background = Image.fromarray((truth < 1).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))
    boundary = np.asarray(has_foreground, dtype=bool) & np.asarray(has_background, dtype=bool)
    if not boundary.any():
        raise ValueError("Ground truth has no measurable boundary at the evaluation resolution.")
    return boundary


def truth_on_grid(native_gt, size):
    truth = on_grid(native_gt.convert("L"), size)
    return truth, boundary_on_grid(truth)


def evaluate_image(name, source, gt, comparison_path=None, *, model="fast"):
    if gt.size != source.size:
        raise ValueError(f"{name}: ground-truth dimensions differ from the source.")
    size = source.size
    if comparison_path is not None:
        external, digest = read_comparison(comparison_path, size)
        size = external.size
    truth, boundary = truth_on_grid(gt, size)
    # Send the original RGB pixels to inference in both modes. Only predicted alpha is resampled.
    with remove_background(source, refine=False, model=model) as raw, remove_background(source, refine=True, model=model) as refined:
        raw_full, raw_edge = score(on_grid(raw.getchannel("A"), size), truth, boundary)
        refined_full, refined_edge = score(on_grid(refined.getchannel("A"), size), truth, boundary)
    row = dict(zip(BASE_COLUMNS, (name, raw_full, refined_full, raw_edge, refined_edge)))
    if comparison_path is not None:
        other_full, other_edge = score(on_grid(external, size), truth, boundary)
        row.update(zip(COMPARISON_COLUMNS, (
            other_full, other_edge, refined_full - other_full, refined_edge - other_edge,
            source.width, source.height, *size, digest,
        )))
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path, help="input_training_lowres.zip")
    parser.add_argument("alphas", type=Path, help="gt_training_lowres.zip")
    parser.add_argument("--csv", type=Path, help="Write per-image scores")
    parser.add_argument("--model", choices=("fast", "detail"), default="fast", help="Local model used for raw and refined runs (default: fast)")
    parser.add_argument("--comparison-dir", type=Path, help="Score uncropped transparent PNGs named GT01.png through GT27.png on each supplied output's grid")
    parser.add_argument("--allow-partial", action="store_true", help="Score only available named comparison outputs and print missing cases")
    args = parser.parse_args()
    if args.allow_partial and args.comparison_dir is None:
        parser.error("--allow-partial requires --comparison-dir")
    validate_archive(args.inputs, INPUT_DIGEST)
    validate_archive(args.alphas, ALPHA_DIGEST)
    print(f"Local model: {args.model} (raw and refined).", flush=True)
    names = NAMES
    if args.comparison_dir is not None:
        try:
            names, missing = comparison_names(args.comparison_dir, args.allow_partial)
        except ValueError as error:
            parser.error(str(error))
        print(f"Comparison coverage: {len(names)}/{len(NAMES)} named images.")
        if missing:
            print("Partial cohort. Missing: " + ", ".join(missing))
    rows = []
    with ZipFile(args.inputs) as inputs, ZipFile(args.alphas) as alphas:
        for name in names:
            with Image.open(io.BytesIO(inputs.read(name))) as source, Image.open(io.BytesIO(alphas.read(name))) as gt:
                path = args.comparison_dir / name if args.comparison_dir else None
                try:
                    row = evaluate_image(name, source, gt, path, model=args.model)
                except (OSError, ValueError) as error:
                    parser.error(f"{name}: {error}")
            rows.append(row)
            details = (f"{name}  full {row['raw_mae']:.5f} -> {row['refined_mae']:.5f}  "
                       f"edge {row['raw_boundary_mae']:.5f} -> {row['refined_boundary_mae']:.5f}")
            if path:
                details += (f"  external {row['comparison_mae']:.5f}/{row['comparison_boundary_mae']:.5f}"
                            f"  refined - external {row['refined_minus_comparison_mae']:+.5f}/"
                            f"{row['refined_minus_comparison_boundary_mae']:+.5f}"
                            f"  grid {row['grid_width']}x{row['grid_height']}")
            print(details, flush=True)
    values = np.array([[row[column] for column in BASE_COLUMNS[1:]] for row in rows])
    raw_full, refined_full, raw_edge, refined_edge = values.mean(axis=0)
    print(f"Macro mean ({len(rows)} images, lower is better):")
    print(f"  Full alpha MAE:     {raw_full:.6f} -> {refined_full:.6f}")
    print(f"  Boundary alpha MAE: {raw_edge:.6f} -> {refined_edge:.6f}")
    print(f"  Boundary wins:      {(values[:, 3] < values[:, 2]).sum()}/{len(rows)}")
    headings = BASE_COLUMNS
    if args.comparison_dir:
        other_full, other_edge, delta_full, delta_edge = np.mean([
            [row[col] for col in COMPARISON_COLUMNS[:4]] for row in rows
        ], axis=0)
        print(f"  Supplied results:   full {other_full:.6f}, boundary {other_edge:.6f}")
        print(f"  Refined - supplied: full {delta_full:+.6f}, boundary {delta_edge:+.6f}")
        for label, column in (("Full", COMPARISON_COLUMNS[2]), ("Boundary", COMPARISON_COLUMNS[3])):
            delta = np.array([row[column] for row in rows])
            print(f"  {label} refined vs supplied: {(delta < 0).sum()} lower / {(delta > 0).sum()} higher / {(delta == 0).sum()} tied")
        headings = BASE_COLUMNS + COMPARISON_COLUMNS
    if args.csv:
        with args.csv.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=headings)
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()
