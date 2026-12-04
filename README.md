# Cutout

Upload, drop or paste an image. Copy or download its transparent PNG. The app
keeps the requested simple controls: Back, Add image / paste another, Copy image
and Download PNG.

**Processing now runs in the browser.** Images stay on the device. The built app
works on a plain static server, including Cloudflare Pages, without Python,
Workers, a paid removal API or a processing backend.

## Run

Use Node 22 or newer:

```sh
npm ci
npm run build
npm run preview
```

Open [Cutout](http://127.0.0.1:8765/). Deploy the generated `dist` folder using
[the Cloudflare Pages settings](HOSTING.md). The repository stays private; no
public deployment is claimed.

The first build downloads pinned model weights. First use in each browser also
downloads and prepares its selected model/runtime. Later images reuse a warm
worker session and verified cached engine assets. First-use and warm timings
are reported separately.

## Engine

WebGPU-capable browsers use a full-resolution BiRefNet Lite graph with foreground
recovery. WASM supplies a lower-memory CPU fallback, and uncertain GPU masks can
retry float32 processing. Source-resolution matting refines boundaries and keeps
original transparency. The output retains the original displayed dimensions,
up to 16 megapixels. See [ENGINE.md](ENGINE.md) for the pipeline, model sources,
checksums, caching and backend differences.

Copy uses the browser PNG clipboard API with a success message and a download
fallback when access is denied or unsupported. Back clears the displayed image
and cancels active work. No guide, examples, inspection toolbar or settings
sidebar is included in the built app.

## Verify

```sh
npm test
npm run test:static
```

Reproduce actual browser inference on the published alpha-matting training inputs:

```sh
node tools/browser-benchmark.mjs --inputs=PATH_TO_INPUTS --out=.jury/run --url=http://127.0.0.1:8765 --backend=auto --count=27
.venv/Scripts/python.exe tools/score_browser.py --run .jury/run --inputs PATH_TO_INPUTS --truth PATH_TO_VERIFIED_GT_ZIP
```

The scoring utility uses the dependencies in `requirements.txt`. The original
Python model, benchmark and HTTP tests are retained for comparison. They are not
required by the static build or Cloudflare deployment.

Current results and limits are recorded in [QUALITY.md](QUALITY.md). The earlier
[27-image Python evaluation](evaluation/2026-11-21/report.md) and [refinement timing
check](evaluation/2026-11-30/report.md) describe earlier versions. A fresh remove.bg
latency comparison could not be completed because the observed upload URL
redirected to a Canva error page; the current comparison uses the three
previously verified preview exports and labels them as historical.

## Credits

BiRefNet, its browser graph exports, U2-Net and ONNX Runtime retain their notices
under `third_party`; the build distributes them under `licenses`. Model weights
are downloaded during build and are not committed to Git. IBM Plex fonts retain
their licenses. Unslop by Damir Sokolovsky (@heydamir), CC BY 4.0, informed the
interface work. Historical citrus proof assets credit Evan-Amos, CC BY-SA 3.0;
they are not loaded by the current app.
