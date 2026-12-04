# Browser background removal

The shipping frontend runs in a dedicated module worker using ONNX Runtime Web
1.31.1. It does not use the legacy `/api/cutout` endpoint. Uploaded image bytes
remain on the device; model/runtime downloads are same-origin static GETs.

## Pipeline

1. Decode the still image and retain its source alpha. An entirely transparent
   image skips model loading. Inputs are limited to 20 MiB and 16 megapixels.
2. Select a full-resolution BiRefNet Lite float16 WebGPU graph when shader-f16 is
   available, or the lower-memory 512px float32 WASM graph. GPU initialization or
   execution failures can retry CPU, then the compact U2-NetP compatibility model.
3. Normalize RGB with the model's ImageNet mean/std, run the model and calibrate
   its sigmoid alpha with the same min/max rule as the existing Python engine.
   A GPU mask with more than 35% mid-opacity pixels requests a float32 retry.
   This is an uncertainty heuristic, not a guarantee of correct foreground.
4. Resize alpha to the original image. Source-resolution color matting estimates
   nearby foreground/background colors, adjusts supported mixed pixels and
   recovers foreground color at confident edges. One reusable uint32 integral
   allocation bounds refinement scratch memory to about 8.4 MB.
5. On opaque GPU inputs, the compact model checks for substantial adjoining
   subject regions the detail model missed. Restoration requires strong silhouette
   agreement, exterior connectivity, thickness and adjacent color support.
   Enclosed holes remain open. This ports the existing conservative Python rule.
6. Cap opacity by source alpha, clear RGB wherever output alpha is zero, and
   encode an original-dimension transparent PNG. Copy and download use that PNG.

The main and float32 retry workers can remain warm together after a retry.
Cancelling active work terminates their sessions. No photographs or output PNGs
are put in Cache Storage; it contains only verified compressed engine shards.
The cost of retrying is included in the client-reported processing duration.

## Model provenance

- GPU: [wonfy/BiRefNet_lite-ONNX-webgpu](https://huggingface.co/wonfy/BiRefNet_lite-ONNX-webgpu),
  revision `c40eaa22fb1af9edcf75c7b79d25ed8a8e901140`, float16 weights with float32
  input/output and a 1024 × 1024 input. The publisher rewrote graph operations for
  WebGPU buffer limits. This project does not claim to have trained those weights.
- CPU: [h143N/birefnet-lite-512-chunked](https://huggingface.co/h143N/birefnet-lite-512-chunked),
  revision `d0b0c299a1d10b0a57b04d0f1f6088d5c0d6ebf2`, float32, 512 × 512,
  derived from the MIT-licensed BiRefNet Lite export by Studio Ludens.
- Support/compatibility: U2-NetP from the pinned rembg release, with the existing
  SHA-256 pin. Model notices are retained under `third_party` and in the build.

`tools/build.mjs` pins original lengths and digests. Each compressed shard has
its own compressed and decoded SHA-256. The manifest identifies the decoded full
model and input size. Static verification reconstructs and checks every asset.

## Evaluation

Use `tools/browser-benchmark.mjs` against the built static server to save actual
browser PNGs, timings, environment, input/output hashes and network observations.
`tools/score_browser.py` checks those hashes and the published ground-truth ZIP
before scoring alpha. Native and remove.bg preview grids remain distinct; paired
scores area-average the local and reference masks onto the downloaded preview's
grid and recompute the boundary there.

The dated report records the shipping automatic path and the separately tested
CPU fallback, including errors and historical remove.bg coverage. Neither
fallbacks nor warm-session speed imply universal superiority or first-visit
latency. The Python engine and its API remain in the repository as a comparison
implementation; the current app is built and served through npm.
