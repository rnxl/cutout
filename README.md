# Cutout

Static, on-device background removal with upload, drag and drop, paste, copy and
PNG download. Image processing runs in a browser worker using WebGPU or WASM.

## Hosting

[Open Cutout](https://rnxl.github.io/cutout/). Pushes to `main` build and publish
the static app through the GitHub Pages workflow. The repository uses only `main`.

To build locally, use Node 22 and run `npm ci && npm run build`. The output is
`dist`. Set `PUBLIC_URL` to the full HTTPS site URL, including any path, to emit
the matching canonical URL and sitemap.

Cloudflare Pages is also supported:

- Framework preset: None
- Build command: `npm ci && npm run build`
- Build output directory: `dist`
- Node version: 22
- Production branch: `main`

`wrangler.jsonc` declares the Pages output directory. Preserve the generated
`_headers` file: it supplies the isolation headers required for threaded WASM.

The build downloads pinned model weights, verifies their SHA-256 hashes, and
creates compressed shards below the Pages asset limit. Model files are cached
locally in the ignored `models` directory and are not committed to Git.
The browser downloads only its selected engine path and caches verified assets.
Images stay on the device.

Model/runtime notices are retained in `third_party` and copied into the deployed
site. Font licenses remain beside the font files.

Interface guidance: [Unslop](https://heydamir.design/unslop) by Damir Sokolovsky
([@heydamir](https://x.com/heydamir)), licensed under CC BY 4.0.
