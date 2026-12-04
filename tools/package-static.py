"""Package only the built static Pages site and verify every archive member."""
from pathlib import Path
import hashlib
import json
from zipfile import ZipFile, ZIP_STORED
root = Path(__file__).resolve().parents[1]
dist = root / "dist"
files = sorted(p for p in dist.rglob("*") if p.is_file())
assert files and (dist / "index.html").is_file()
manifest = {"application": "Cutout static Pages build", "deployed": False, "files": []}
for path in files:
    assert path.resolve().is_relative_to(dist.resolve())
    assert path.stat().st_size <= 25 * 1024 * 1024
    manifest["files"].append({"path": path.relative_to(dist).as_posix(), "bytes": path.stat().st_size,
                              "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
archive = root.parent / "cutout-pages.zip"
with ZipFile(archive, "w", compression=ZIP_STORED) as output:
    for path in files:
        output.write(path, path.relative_to(dist).as_posix())
    output.writestr("deployment-manifest.json", json.dumps(manifest, indent=2))
with ZipFile(archive) as output:
    assert output.testzip() is None
    for item in manifest["files"]:
        assert hashlib.sha256(output.read(item["path"])).hexdigest() == item["sha256"]
print(json.dumps({"archive": str(archive), "members": len(files) + 1, "bytes": archive.stat().st_size,
                  "sha256": hashlib.sha256(archive.read_bytes()).hexdigest()}))
