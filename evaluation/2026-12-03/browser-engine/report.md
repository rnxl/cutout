# Browser engine and static Pages verification — 3 December 2026

Cutout now processes images on the visitor's device in a dedicated browser
worker. The built app uses WebGPU with a CPU/WASM compatibility path and no
processing backend. The simple upload, back, add/paste, copy and download flow
is retained.

## Quality against the previous default

Actual browser exports were scored on all 27 original RGB photographs from
Rhemann et al.'s published alpha-matting training collection. Whole-image and
boundary MAE measure absolute alpha error on a 0–1 scale; lower is better. The
boundary includes fractional alpha and a four-pixel neighborhood. Images carry
equal weight. Source and output hashes were checked before scoring.

| Method | Whole-image MAE | Boundary MAE |
| --- | ---: | ---: |
| Previous Python Fast default | 0.079836 | 0.160507 |
| New automatic browser pipeline | 0.024517 | 0.082992 |
| Previous Python Fine detail | 0.023830 | 0.080653 |
| Browser CPU-only fallback | 0.046845 | 0.118210 |

Against the former default, whole-image error fell **69.3%**, and boundary error
fell **48.3%**. The automatic pipeline won **25/27** images on each metric.
Whole-image losses were GT07 and GT21; boundary losses were GT07 and GT25.
The older CPU Fine detail engine retains slightly lower average errors than
the new browser path. No universal quality win is claimed.

The historical 18/9 development/validation grouping is retained in the CSV. The
new automatic path scores 0.015208 whole /
0.065851 boundary on the 18-image group and
0.043134 / 0.117275 on the nine-image
group. This collection was already used in earlier project evaluations; it is
not a new unseen holdout. The uncertainty check was developed after observing
GT12/GT13 in the development group. No trimap or target mask is sent to inference.

The GPU path uses full-resolution BiRefNet with source-color matting and a
compact-model foreground agreement check. It recovered supported regions on
GT01, GT11 and GT22. Two uncertain GPU masks, GT12 and GT13, retried float32 CPU
processing. Retry time is included in the automatic run's timings. The separately
scored CPU fallback uses the smaller 512px graph and has weaker results,
particularly in the nine-image group; it is not equivalent to the GPU path.

[Per-image automatic scores](automatic-scores.csv) ·
[CPU fallback scores](cpu-fallback-scores.csv) ·
[Machine-readable summary](summary.json)

## remove.bg comparison

A fresh REA run visited `https://www.remove.bg/upload` on 3 December 2026. It
redirected to Canva's image-upload route with a remove_bg_sunsetting campaign
parameter, and the destination displayed an error page. This is the observed
route, not a claim that every remove.bg entrypoint or account behaves identically.
No fresh export or fresh latency comparison was possible in that run.
REA parent evidence: `ev_86ede9fc303d0a6f09a84e669fb34c26e7d50979800f84062fecf5b335a68606`.

The paired comparison therefore reuses the **three verified free-preview PNGs**
from the earlier evaluation (GT01–GT03). Their original source hashes and PNG
hashes were rechecked. The downloaded preview stays at its own dimensions;
local and reference alpha are area-averaged onto that grid, and the boundary is
recomputed there. These are historical output comparisons, not a current service
benchmark or a comparison with paid full-resolution output.

| Three historical pairs | Whole-image MAE | Boundary MAE |
| --- | ---: | ---: |
| New automatic browser output | 0.007966 | 0.037390 |
| Verified remove.bg previews | 0.007377 | 0.038561 |

The local output wins one image and loses two on both metrics. Its average
boundary error is lower on this small subset, while average whole-image error
is higher. This does **not** establish that Cutout outperforms remove.bg overall.

## Speed on the matched originals

The same GT01, GT02 and GT03 originals ran after each engine had warmed up.
The browser check used a warmed session after processing citrus; each PNG ran
once. Each Python model ran two rounds after its own warmup. Times include
image decode, processing/refinement and PNG encoding, and exclude file chooser,
UI validation and external service network latency. Python used its existing
four-thread CPU configuration; the headless Edge browser used the Intel
Gen-12LP hardware adapter on this Windows machine.

| Method | Warm median | Samples |
| --- | ---: | ---: |
| Previous Fast CPU | 0.543 s | 6 |
| Previous Fine detail CPU | 11.000 s | 6 |
| New automatic browser high-quality path | 7.493 s | 3 |

The new high-quality path is **1.47× faster** than the prior CPU Fine detail
path in this small matched test. The compact Fast engine remains substantially
quicker, with its higher measured alpha error. The new default improves quality;
it is not a latency improvement over that compact Fast mode.

Across the full automatic 27-image run, median time after the first result was
8.38 s. First result was 15.57 s on the local static
server, including preparation. The first CPU retry took about 18.8 s because its
float32 model was not yet prepared. Real first-visit Cloudflare latency is
unmeasured and also depends on download speed.

[Python timings](python-timings.csv) · [Matched browser timings](browser-timings.csv)

## Static deployment and functional checks

- The automatic and forced-CPU browser runs each exported all 27 PNGs using only
  same-origin GET requests. No image POSTs or external inference calls occurred.
- The final static app passed real desktop image processing, PNG download,
  byte-matched Copy image payload, denied-copy recovery, Back cancellation,
  add/paste, invalid input and 390px/320px layouts. Upload and result axe scans
  report zero violations, and no page errors were recorded. Back responded in
  38 ms in this check.
- Clipboard reads/writes were mocked at the browser boundary; the OS clipboard
  was untouched. This does not establish a native clipboard round trip.
- An entirely transparent image produced a PNG without loading the model or
  runtime. Original image dimensions and transparency were verified separately.
- Nine browser-matting/recovery unit tests, four full static-asset checks and all
  37 retained Python tests passed. Production npm audit reports zero findings.
- Model/runtime assets use lossless gzip shards, compressed and decoded hashes,
  and browser caching. Typical first engine transfer is about
  89.1 MiB for the GPU path, or
  160.7 MiB for CPU. A retry can need both.
  Warm timings do not include first-visit downloads. The complete built output
  is about 251 MiB, but each visitor downloads only the selected engine path.
- Every file is below Cloudflare Pages' 25 MiB asset limit. The largest compressed
  asset in this build is 15,560,349 bytes. The static output has no Python,
  Workers or Pages Functions. COOP/COEP and a same-origin content policy were
  exercised through the local static server.

Cloudflare deployment is **not verified**. Wrangler reported no authenticated
account, and no public service was created. The repository and static package
are ready for the settings in [HOSTING.md](../../../HOSTING.md). Headless phone
width checks are not physical-phone performance evidence.

Sources: [original dataset and benchmark](https://static.alphamatting.com/datasets.html),
[WebGPU graph export](https://huggingface.co/wonfy/BiRefNet_lite-ONNX-webgpu),
[CPU graph export](https://huggingface.co/h143N/birefnet-lite-512-chunked),
[ONNX Runtime Web deployment](https://onnxruntime.ai/docs/tutorials/web/deploy.html),
[Cloudflare Pages limits](https://developers.cloudflare.com/pages/platform/limits/).

## Prepared upload archive

`cutout-pages.zip` contains 53 built assets and a deployment manifest. All 54 ZIP
members were read back and verified. Size: 262,710,880 bytes. SHA-256:
`caf4e6005e0d9f6a6fdcf24ac8f50b476ce5a6ba3f35a9127b22570a64a2e99a`.
The ZIP is a local prepared artifact, not a deployed service.
