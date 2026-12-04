# Cutout

Static, on-device background removal with upload, drag and drop, paste, copy and
PNG download. Image processing runs in a browser worker using WebGPU or WASM.

## Cloudflare Pages

- Framework preset: None
- Build command: `npm ci && npm run build`
- Build output directory: `dist`
- Node version: 22
- Production branch: `codex/cutout-bench`

`wrangler.jsonc` declares the Pages output directory. Preserve the generated
`_headers` file: it supplies the isolation headers required for threaded WASM.

The build downloads pinned model weights, verifies their SHA-256 hashes, and
creates compressed shards below the Pages asset limit. Model files are cached
locally in the ignored `models` directory and are not committed to Git.
The browser downloads only its selected engine path and caches verified assets.
Images stay on the device.

After assigning a public HTTPS origin, optionally set `PUBLIC_ORIGIN` to that
bare origin and rebuild to generate the matching canonical URL and sitemap.

Model/runtime notices are retained in `third_party` and copied into the deployed
site. Font licenses remain beside the font files.

Interface guidance: [Unslop](https://heydamir.design/unslop) by Damir Sokolovsky
([@heydamir](https://x.com/heydamir)), licensed under CC BY 4.0.
