# Current engine verification

The current app runs background removal entirely in a browser worker and builds
as a static Cloudflare Pages site. Image requests do not reach a removal API.
The upload, back, add/paste, copy and download interface remains simple.

On all 27 benchmark photos, actual automatic browser exports reduced whole-image
alpha error **69.3%** and boundary error **48.3%** against the former Fast default,
winning **25/27** images on each metric. Whole-image MAE is **0.024517**, versus
0.079836 for Fast and 0.023830 for the retained Python Fine detail engine.

The matched warm three-image browser median was **7.49 s**, versus
**11.00 s** for the prior CPU Fine detail path: **1.47×** throughput.
The former compact Fast path remains faster at **0.54 s** with its higher
measured error. First-visit asset download and preparation are separate costs.

The remove.bg comparison uses only three previously verified previews. The new
output wins one and loses two; current superiority and latency are unproven.
The fresh uploader visit redirected to a Canva error page.

Nine matting/recovery tests, four static-integrity tests and 37 retained Python
tests passed. Real static browser workflows cover desktop/phone layouts,
processing, copy/download, cancellation and paste. Clipboard uses fixtures;
physical devices, a native clipboard round trip and public deployment are
unverified. No current visual jury score or all-8 claim is made for this version.

See the [full report and per-image CSVs](evaluation/2026-12-03/browser-engine/report.md)
and [Cloudflare deployment settings](HOSTING.md). The CLI is not authenticated,
so the prepared static app has not been deployed to a public Cloudflare URL.
