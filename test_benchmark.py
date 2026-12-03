import contextlib
import csv
import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageFilter

import benchmark


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.name = "GT01.png"
        self.path = self.root / self.name

    def test_complete_explicit_partial_and_empty_coverage(self):
        for partial in (False, True):
            (self.root / "unrelated.png").touch()
            with self.assertRaisesRegex(ValueError, "No named"):
                benchmark.comparison_names(self.root, partial)
        self.path.touch()
        with self.assertRaisesRegex(ValueError, "Missing comparison"):
            benchmark.comparison_names(self.root, False)
        names, missing = benchmark.comparison_names(self.root, True)
        self.assertEqual(names, [self.name])
        self.assertEqual(missing, list(benchmark.NAMES[1:]))
        for name in missing:
            (self.root / name).touch()
        self.assertEqual(benchmark.comparison_names(self.root, False), (list(benchmark.NAMES), []))

    def test_rejects_invalid_format_geometry_and_animation(self):
        self.path.write_bytes(b"fake image data")
        with self.assertRaises(OSError):
            benchmark.read_comparison(self.path, (80, 40))
        for mode, size, fmt, issue in (
            ("RGB", (80, 40), "PNG", "alpha channel"),
            ("RGBA", (80, 40), "WEBP", "still PNG"),
            ("RGBA", (41, 24), "PNG", "aspect"),
            ("RGBA", (82, 41), "PNG", "upscaled"),
        ):
            with self.subTest(mode=mode, size=size, fmt=fmt):
                Image.new(mode, size).save(self.path, format=fmt)
                with self.assertRaisesRegex(ValueError, issue):
                    benchmark.read_comparison(self.path, (80, 40))
        image = Image.new("RGBA", (80, 40), "white")
        image.save(self.path, save_all=True, append_images=[Image.new("RGBA", image.size, "black")], duration=100)
        with self.assertRaisesRegex(ValueError, "still PNG"):
            benchmark.read_comparison(self.path, image.size)
        # A difference of one output pixel in the rounded shorter edge is permitted.
        Image.new("RGBA", (40, 21)).save(self.path)
        alpha, digest = benchmark.read_comparison(self.path, (80, 40))
        self.assertEqual(alpha.size, (40, 21))
        self.assertEqual(digest, hashlib.sha256(self.path.read_bytes()).hexdigest())

    def test_exact_fractional_area_footprints(self):
        mask = Image.fromarray(np.tile(np.array([0, 255, 0], dtype=np.uint8), (3, 1)))
        np.testing.assert_allclose(benchmark.on_grid(mask, (2, 2)), np.full((2, 2), 1/3), atol=1e-7)
        truth, edge = benchmark.truth_on_grid(mask, mask.size)
        self.assertEqual(benchmark.score(mask, truth, edge), (0, 0))
        with self.assertRaisesRegex(ValueError, "same evaluation grid"):
            benchmark.score(truth[:1], truth, edge)

    def test_native_grid_matches_original_four_pixel_boundary(self):
        values = np.zeros((25, 30), dtype=np.uint8)
        values[:, 13:] = 255
        values[4:6, 5] = 77
        mask = Image.fromarray(values)
        expected = (np.asarray(mask.filter(ImageFilter.MaxFilter(9))) > 0) & (
            np.asarray(mask.filter(ImageFilter.MinFilter(9))) < 255)
        np.testing.assert_array_equal(benchmark.boundary_on_grid(benchmark.on_grid(mask, mask.size)), expected)

    def test_preview_scores_all_three_on_output_grid_after_original_size_inference(self):
        # A 40x40 source with a center-crossing edge. At 20x20 the edge band
        # covers 8 columns. The wrong 4-pixel band measured at source size covers only 4.
        truth = Image.new("L", (40, 40))
        truth.paste(255, (20, 0, 40, 40))
        incorrect = truth.copy()
        incorrect.paste(255, (12, 0, 14, 40))
        sample = Image.new("RGB", truth.size, (10, 41, 203))
        external = Image.new("RGBA", (20, 20), "black")
        external.putalpha(truth.resize(external.size, Image.Resampling.BOX))
        external.save(self.path)
        received = []

        def prediction(source, refine, model):
            received.append((source.size, source.mode, source.tobytes(), refine, model))
            output = source.convert("RGBA")
            output.putalpha(incorrect if refine else truth)
            return output

        with patch.object(benchmark, "remove_background", side_effect=prediction):
            row = benchmark.evaluate_image(self.name, sample, truth, self.path, model="detail")
        self.assertEqual(received, [(sample.size, "RGB", sample.tobytes(), refine, "detail") for refine in (False, True)])
        self.assertEqual(row["comparison_mae"], 0)
        self.assertEqual(row["comparison_boundary_mae"], 0)
        self.assertEqual(row["raw_mae"], 0)
        self.assertEqual(row["raw_boundary_mae"], 0)
        self.assertAlmostEqual(row["refined_mae"], 1/20)
        self.assertAlmostEqual(row["refined_minus_comparison_boundary_mae"], 1/8)
        self.assertEqual((row["grid_width"], row["grid_height"]), (20, 20))

    def test_partial_cli_reports_coverage_and_preserves_legacy_csv_prefix(self):
        truth = Image.new("L", (16, 16))
        truth.paste(255, (8, 0, 16, 16))
        original = Image.new("RGB", truth.size)
        inputs, alphas = self.root / "inputs.zip", self.root / "alphas.zip"
        for archive, image in ((inputs, original), (alphas, truth)):
            png = io.BytesIO()
            image.save(png, "PNG")
            with ZipFile(archive, "w") as files:
                files.writestr(self.name, png.getvalue())
        rgba = original.convert("RGBA")
        rgba.putalpha(truth)
        rgba.save(self.path)
        report = self.root / "scores.csv"
        args = ["benchmark.py", str(inputs), str(alphas), "--csv", str(report),
                "--comparison-dir", str(self.root), "--allow-partial"]
        output = io.StringIO()
        with (
            patch("sys.argv", args),
            patch.object(benchmark, "INPUT_DIGEST", hashlib.sha256(inputs.read_bytes()).hexdigest()),
            patch.object(benchmark, "ALPHA_DIGEST", hashlib.sha256(alphas.read_bytes()).hexdigest()),
            patch.object(benchmark, "remove_background", side_effect=lambda *a, **kw: rgba.copy()),
            contextlib.redirect_stdout(output),
        ):
            benchmark.main()
        self.assertIn("1/27", output.getvalue())
        self.assertIn("Local model: fast (raw and refined).", output.getvalue())
        self.assertIn("Missing: GT02.png", output.getvalue())
        self.assertIn("0 lower / 0 higher / 1 tied", output.getvalue())
        with report.open(newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            self.assertEqual(reader.fieldnames[:7], benchmark.BASE_COLUMNS + ["comparison_mae", "comparison_boundary_mae"])
            rows = list(reader)
        self.assertEqual([row["image"] for row in rows], [self.name])
        self.assertEqual(float(rows[0]["refined_minus_comparison_mae"]), 0)


if __name__ == "__main__":
    unittest.main()
