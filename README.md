# Cutout

Drop an image, upload it, or paste it. Cutout removes the background automatically
and gives you a transparent PNG at the photo's displayed dimensions. The opening
screen focuses on upload; the result opens in Cutout view with download first.
Model selection and refinement live under **Options**. Uploads stay in memory
on the loopback server. The input limit is 20 MiB and 16 megapixels.

File drops work across the app page, including outside the upload panel. A
full-page cue appears during a file drag and clears when it leaves or is
dropped. The **Paste image** action uses the browser clipboard API; keyboard
paste also works, with an upload/keyboard fallback if clipboard access is denied.
**Try an example** opens the actual citrus comparison on demand.

The light-table editor includes a movable comparison, a white-on-black **Matte**
view of the actual result alpha, and **100% pixels** for original-pixel inspection.
The comparison strip reveals original, matte, and cutout together. It uses the
same result image for both cutout and matte, so the views stay aligned.
The phone layout places download immediately after the preview and status, before inspection controls.
The [workspace guide](http://127.0.0.1:8765/guide.html) explains model selection
and the original, cutout, and matte views.

The bundled sample uses a lossless WebP preview with verified identical alpha
and visible RGB at its original dimensions. Its download remains the full PNG.
The guide includes native-pixel crops of the actual input and PNG result.
Its whole-image proofs use smaller display previews; the edge crops and exported
PNG retain their visible pixels. Both server entrypoints negotiate gzip for
text assets.
PNG export clears RGB only where alpha is zero, so fully removed pixels carry
no hidden source colors. Alpha and every nonzero-alpha pixel remain unchanged.
The bundled citrus export fell from 847,791 to 751,517 bytes in the measured
comparison; file-size gains depend on the image.

The guide's **Inspect this edge** action opens the marked sample rind at its
original pixel position and 100% scale. Both guide proof groups use keyboard
tabs on phones, keeping the same edge in place while switching its view.

UI fonts are self-hosted IBM Plex Sans and IBM Plex Mono; their licenses are in
`static/fonts`. Motion uses the vendored GSAP and Lenis distributions with their
upstream notices retained. The workspace is still at rest and honors reduced
motion. The design process credits Unslop by Damir Sokolovsky (@heydamir), CC BY 4.0.

## Run on Windows

Run these commands from this directory using Python 3.12 (tested with 3.12.10).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe setup_model.py
.\.venv\Scripts\python.exe server.py
```

Open [Cutout](http://127.0.0.1:8765/). With the dependencies and model installed, only the last command is needed. Use Ctrl+C in the server terminal to stop it. To choose another port, pass `--port 8766`.

## Prepare public hosting

[HOSTING.md](HOSTING.md) documents the separate Flask/Waitress entrypoint,
Docker build, public-origin configuration, indexing switch, capacity limits,
and launch checks. The hosting package is prepared; no public service has been
deployed. A CPU container host or server and its real HTTPS origin are still
required. Hosted mode clearly tells visitors that photos are uploaded to the
server for processing, while the loopback editor keeps its local wording.

The editor also displays the elapsed time for each completed cutout. See the
[local performance check](evaluation/2026-11-30/report.md) for the measured
improvement and the limits of that comparison.

To install **Fine detail**, run `.\.venv\Scripts\python.exe setup_model.py --model detail` once. It verifies the 224 MB detail weights and the 4.6 MB compact weights. Select **Fine detail** in the editor's **Model** menu. Selecting it on an existing result reruns the current photo.

## Processing

**Fast** uses U²-NetP at 320 × 320. **Fine detail** uses BiRefNet Lite at 1024 × 1024 to pick up foreground structures such as strands of hair and gaps in foliage. Both run locally on CPU. With **Refine edges** on, the engine samples nearby foreground and background colors at the original resolution. It adjusts alpha where those colors explain the observed pixel. On opaque source photos it also reduces color picked up from the old background around partially transparent edges. Existing transparency bounds the output alpha. Turning refinement off returns the resized model mask. [U²-Net](https://github.com/xuebinqin/U-2-Net) · [BiRefNet Lite model card](https://huggingface.co/ZhengPeng7/BiRefNet_lite)

The editor sends image bytes to `POST /api/cutout?refine=1`. Pass `model=detail` to select Fine detail, or omit the model to use Fast. Pass `refine=0` for that model's raw result. Success returns `image/png`. Errors return JSON with an `error` string. The server processes one image at a time. Concurrent jobs return HTTP 429, and missing or invalid weights return HTTP 503 with setup guidance.

With both **Fine detail** and **Refine edges** selected, the compact model also checks for substantial foreground regions the detail model missed. When the silhouettes broadly agree, the engine can restore a missing region if its colors match the adjacent foreground. Enclosed holes stay open. This recovered an overlapping flower on GT01. During CPU profiling the two-model path peaked near 6 GiB of process memory on this Windows host.

REA exercised the public remove.bg upload page and its built-in example. The observed editor exposed upload, drop, paste, cutout, and download controls. This implementation uses its own local model and API. REA evidence IDs were `ev_3d48dcaeb18b907811352ade4efd9f9a78bcb0909262999f37cd69c745a19ecb` and `ev_c8fa1ac82dcf9703d949a370aefea11441964d5624262b847ac055ba31cc9ebf`. [Reference editor](https://www.remove.bg/upload)

## Quality check

The Fine detail evaluation compares both local models on all 27 photos and includes verified remove.bg previews wherever available. [Head-to-head scores and examples](evaluation/2026-11-21/report.md)

The evaluation uses all 27 low-resolution training photos with published ground-truth alpha from Rhemann, Rother, Wang, Gelautz, Kohli, and Rott, *A Perceptually Motivated Online Benchmark for Image Matting*, CVPR 2009. The model receives the RGB photos alone. The score is the mean absolute difference in alpha on a 0–1 scale, averaged equally across photos. The boundary region includes fractional-opacity pixels and a four-pixel margin around opacity transitions. These are local evaluation metrics on the public training split. [Dataset and original benchmark](https://static.alphamatting.com/datasets.html)

| Lower is better | Raw U²-NetP | Refined |
| --- | ---: | ---: |
| Boundary alpha error | 0.172660 | 0.160507 |
| Whole-image alpha error | 0.081052 | 0.079836 |

Boundary error fell on 24 images, rose on GT24 and GT25, and stayed equal on GT26. GT13 remained difficult, with whole-image error above 0.54 in both modes. Refinement can remove a fringe where the model found the right subject. A large foreground-selection error can survive it. [Per-image scores](benchmark-results.csv)

To reproduce, download the two low-resolution training archives from the dataset page. The runner checks their SHA-256 hashes.

```powershell
.\.venv\Scripts\python.exe benchmark.py input_training_lowres.zip gt_training_lowres.zip --csv results.csv
.\.venv\Scripts\python.exe -m unittest discover -v
node --check static/studio.js
```

For a head-to-head comparison, add `--comparison-dir PATH` containing the other engine's 27 transparent PNGs, named `GT01.png` through `GT27.png`. Supply uncropped images. If the service exports a smaller preview, the scorer area-averages both local predictions and the ground truth onto that preview's pixel grid. It then recomputes the boundary on that grid. Use `--model detail` to evaluate Fine detail and `--allow-partial` to score a directory with missing photos. Missing comparisons are reported separately.
