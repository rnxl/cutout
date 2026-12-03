"""Verify or install one CPU segmentation model from rembg's ONNX release."""

import argparse
import hashlib
import os
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Model:
    name: str
    path: Path
    url: str
    size: int
    sha256: str


_DIR = Path(__file__).resolve().parent / "models"
_RELEASE = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/"
# Both pins were derived after checking the digest published by rembg.
MODELS = {
    "fast": Model("U2-NetP", _DIR / "u2netp.onnx", _RELEASE + "u2netp.onnx", 4_574_861,
                  "309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8"),
    "detail": Model("BiRefNet Lite", _DIR / "birefnet-lite.onnx",
                    _RELEASE + "BiRefNet-general-bb_swin_v1_tiny-epoch_232.onnx", 224_005_088,
                    "5600024376f572a557870a5eb0afb1e5961636bef4e1e22132025467d0f03333"),
}


def verify_model(path, model=MODELS["fast"]):
    if path.stat().st_size != model.size:
        raise ValueError(f"Incorrect {model.name} model size.")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != model.sha256:
            raise ValueError(f"Incorrect {model.name} model checksum.")


def install_model(model=MODELS["fast"]):
    try:
        verify_model(model.path, model)
        return
    except (FileNotFoundError, ValueError):
        pass
    model.path.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=model.path.parent, delete=False) as temp:
        temp_path = Path(temp.name)
    try:
        with urllib.request.urlopen(model.url, timeout=60) as response, temp_path.open("wb") as dest:
            received = 0
            while chunk := response.read(65536):
                received += len(chunk)
                if received > model.size:
                    raise ValueError("Model download exceeds its expected size.")
                dest.write(chunk)
        verify_model(temp_path, model)
        os.replace(temp_path, model.path)
    finally:
        temp_path.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=MODELS, default="fast")
    requested = parser.parse_args().model
    required = ("fast", "detail") if requested == "detail" else ("fast",)
    try:
        for key in required:
            model = MODELS[key]
            install_model(model)
            print(f"Verified {model.path}")
    except (OSError, ValueError) as error:
        raise SystemExit(f"Could not install {model.name}: {error}")
