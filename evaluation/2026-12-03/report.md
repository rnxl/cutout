# Verification — 3 December 2026

The local editor runs at http://127.0.0.1:8765/. Its prepared hosting entrypoint
was exercised on Windows with Flask and Waitress. No public deployment exists.

## Independent UI review

The reviewer opened all 125 PNGs in the pass-19 evidence, including 19 hover
pairs, 11 keyboard frames, 18 standard phone frames, six reduced-motion frames
and actual upload, download, navigation and marked-edge study states. The
weighted estimate is 8.20; nine of ten categories reach 8.0. SEO remains 7.5
until an actual public HTTPS deployment can be inspected. These are independent
rubric estimates, not Awwwards recognition. See ../../QUALITY.md.

| Page | Throttled phone LCP | CLS | Scroll FPS | Axe violations |
| --- | ---: | ---: | ---: | ---: |
| Editor | 2,188 ms | 0.004 | 60 | 0 |
| Guide | 820 ms | 0 | 60 | 0 |
| Actual 404 | 624 ms | 0.001 | 61 | 0 |

The phone simulation used 390 CSS pixels, 2x pixel ratio, 4x CPU slowdown,
150 ms latency and 1.6 Mbps downstream. All pages have a first-position skip
link, visible focus, no horizontal overflow, no undersized targets, no hidden
text or movement under reduced motion, and no incomplete contrast checks.
The HTTP audit reports 0 FAIL and 0 WARN. These are headless local measurements,
not field evidence. The review predates the invisible-RGB cleanup below;
reviewed compositions, alpha and visible pixels are unchanged.

## Final export and workflow

All 37 project tests pass. The final actual desktop/phone workflow covers
invalid-file recovery, processing, matte, keyboard strip movement, centered
native-pixel zoom, reachable handles at both image extremes, guide proof tabs,
and the marked guide-to-editor action centered on source pixel (244,392).
No page errors were recorded. Browser scripts pass syntax checks and pip check
reports no broken requirements.

The final 1280 x 856 RGBA sample PNG is 751,517 bytes, SHA-256
9ce79bdb54a699c2eec105424cb2ac7a54f0598581b04223fe6028b98a8e47f2.
PNG export zeros RGB only where alpha is zero. Alpha and all nonzero-alpha
pixels are byte-identical; composites on white, black and blue also match.
The sample display preview preserves identical alpha and visible RGBA, and
native crop assets match the sanitized PNG.

The prior sample was 847,791 bytes: the final export is 11.4% smaller. Twelve
alternating export runs including cleanup took 0.6206 seconds before and
0.6162 seconds after. This does not establish a meaningful CPU encoding gain;
the measured benefit is fewer bytes and no source colors stored under zero
alpha. File-size gains depend on the image.

## Hosting

The extracted hosting archive is checked against its SHA-256 file manifest,
then run with its actual Waitress entrypoint on an ephemeral loopback port.
Checks cover model digests, hosted privacy wording, gzip, accurate response
length, canonical origin, robots, sitemap, actual 404, Host/Origin rejection,
and a real 168 x 112 Fast RGBA inference with alpha assertions. The temporary
server is stopped after testing; the user editor stays running.

Public indexing configuration passes WSGI tests with an explicitly labeled
test authority. That proves configuration, not public crawlability. Docker is
unavailable, so the Dockerfile remains unbuilt and unexecuted. See ../../HOSTING.md.

## Engine evidence

The earlier 2026-11-30 report measured 1.34x refinement throughput and 1.11x
warm Fast pipeline throughput after exact uint32 accumulation, with identical
RGBA for that change. Timing excludes PNG encoding and transfer. These are
comparisons against the preceding local implementation. Overall superiority
over remove.bg in quality or speed is not established.
