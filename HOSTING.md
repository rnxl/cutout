# Cloudflare Pages

Cutout is now a static browser application. Cloudflare serves HTML, JavaScript,
fonts, WebAssembly and model shards. The app does not upload photographs or call
a processing API. Python, Flask, Waitress, Docker, Workers and Pages Functions are
not needed for the current frontend.

## Build and preview

Use Node 22 or newer:

```sh
npm ci
npm run build
npm run preview
```

Open http://127.0.0.1:8765. The preview serves `dist` with the same isolation and
content-security headers shipped in `dist/_headers`. Its POST requests return
405, so browser processing is exercised without a server inference endpoint.

The build downloads pinned, SHA-256-verified weights into the ignored `models`
cache. It splits and losslessly gzip-compresses the model/runtime assets. Every
uploaded file is checked against Cloudflare Pages' 25 MiB asset limit. The model
and runtime are served from the same origin and cached by the browser; cached
files are verified before use. Photographs and result images are not cached.

## Git integration

Connect the private `rnxl/cutout` repository in Cloudflare Pages:

- Production branch: `codex/cutout-bench`
- Framework preset: None
- Build command: `npm ci && npm run build`
- Build output directory: `dist`
- Node version: 22 (also recorded in `.node-version`)

`wrangler.jsonc` declares the Pages output directory. Preserve the generated
`_headers`: COOP and COEP enable shared-memory WASM threads. The content policy
restricts connections to this origin; the app needs no external inference URL.
The top-level `404.html` provides a real missing-page response.

After a real HTTPS origin is assigned, optionally set `PUBLIC_ORIGIN` to its bare
origin and rebuild. This adds a matching canonical and sitemap without inventing
a domain. No origin, account ID, API token or secret is embedded in the build.

For Direct Upload from an already authenticated CLI:

```sh
npx wrangler@4.171.0 pages deploy dist --project-name=cutout
```

The local CLI was not authenticated during preparation, so no Cloudflare service
has been created or deployed by this change. The exact deployment name remains
subject to the selected account's existing projects.

## Client requirements and first use

The accelerated path uses WebGPU with shader-f16 and a 1024px BiRefNet model.
Browsers without that capability use a lower-memory 512px float32 model through
WebAssembly. A compact compatibility model is available if initialization fails.
A frame-wide uncertain GPU prediction triggers a float32 retry. Backend outputs
are evaluated separately; the fallback is not claimed to have identical quality.

First use downloads model/runtime assets and prepares the session. These assets
are large; warm-session timings do not represent a first visit over a slow
connection. The worker reuses prepared sessions across images. Cancelling active
processing terminates workers and frees their sessions. An idle Back action keeps
the engine warm while clearing the displayed image.

## Verify before publishing

```sh
npm test
npm run test:static
```

Then open the Pages HTTPS URL, upload/drop/paste a real photograph, copy/download
the result, and test Back and another image. Verify crossOriginIsolated, a real
404, same-origin model GETs, no image POSTs and the browser's selected backend.
Physical-device performance, public hosting and native clipboard round trips
remain separate checks from local headless verification.

Official references: [Pages limits](https://developers.cloudflare.com/pages/platform/limits/),
[Pages headers](https://developers.cloudflare.com/pages/configuration/headers/),
[ONNX Runtime Web deployment](https://onnxruntime.ai/docs/tutorials/web/deploy.html).
