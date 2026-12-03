# Cutout rebrand and upload workflow — 3 December 2026

The product is now named **Cutout**. The entry screen presents upload, drop and
paste; a valid image starts processing automatically. Results open in Cutout
view with full-resolution PNG download first. Model and refinement settings
remain in the collapsed Options disclosure. Upload another is secondary.

The desktop entry includes a real Original/Matte/Cutout proof beside the upload
panel. Phones put upload first. Full sample assets load only when the example
is selected. The guide uses consistent Original, Matte, Cutout ordering.

## Exercised behavior

- A file dropped on the desktop header or phone heading invokes the actual API.
  The page-wide cue clears on leaving, dropping, losing focus or ending a drag.
- File chooser, cancelled chooser, invalid format, oversized image and multiple
  drop paths passed. Rejected files do not send an API request.
- Keyboard paste passed with a synthetic ClipboardEvent. The Paste image button
  passed with a ClipboardItem fixture supplied through a mocked browser read,
  including denied-access fallback. The actual OS clipboard was untouched.
- Actual desktop and phone exports are 1280 × 856 RGBA PNGs, 751,517 bytes,
  SHA-256 `9ce79bdb54a699c2eec105424cb2ac7a54f0598581b04223fe6028b98a8e47f2`.
- Example, comparison, original-pixel edge study, phone proof-tab order and
  ArrowRight/End keyboard navigation passed. Result reveal progresses through
  the aligned image; reduced motion opens the completed result immediately.
- The browser workflow recorded no page errors. Open Options had zero axe
  violations and zero unresolved axe checks.
- All **37 Python tests pass**. The model and inference algorithm were unchanged
  by this rebrand; this pass establishes no new speed or quality advantage over
  remove.bg.

## Measured browser checks

These are synthetic local-browser measurements at 390px, with 4× CPU slowdown,
150 ms latency and 1.6 Mbps downstream; they are not physical-device evidence.

| Page | Mobile LCP | CLS | Scroll FPS |
| --- | ---: | ---: | ---: |
| Upload | 1,280 ms | 0.022 | 60 |
| Guide | 1,376 ms | 0 | 60 |
| 404 | 604 ms | 0.001 | 61 |

All three page reports have zero axe violations, zero contrast checks needing
review, no horizontal overflow, no undersized targets, visible keyboard focus
and a skip link first. Reduced motion has no hidden text or continuing motion.
All captured primary hover targets respond beyond a text color change.
The HTML audit reports **0 FAIL, 0 WARN**. The heaviest estimated page is the
434 KB guide, with about 30 KB gzipped JavaScript. HTTP checks confirm unique
titles/descriptions, a loading preview image and favicon, runtime canonicals,
robots/sitemap, and a genuine HTTP 404.

## Hosting scope

The renamed `cutout-hosting.zip` contains 46 manifest-verified files plus its
manifest. The extracted package ran its actual Waitress entrypoint on Windows;
model digest, gzip HTML, hosted copy, local canonical/robots/sitemap, invalid
Host/Origin and HTTP 404 checks passed. A real 168 × 112 image request returned
RGBA with the expected transparent background and opaque foreground.

Docker was not built because it is unavailable in this workspace. No public
service was deployed. Indexing stays blocked on the loopback app and on an
unconfigured host. The requested publication destination is the private
[rnxl/cutout repository](https://github.com/rnxl/cutout); public discovery remains
a deferred deployment check.

## Independent visual review

A fresh critic inspected all 118 current PNGs and the browser measurements.
This is a rubric-based estimate, not an Awwwards award or affiliation.

| Area | Score |
| --- | ---: |
| Design | 7.7 |
| Usability | 8.2 |
| Creativity | 7.4 |
| Content | 8.2 |
| Semantics/SEO | 8.0 local |
| Animations/Transitions | 8.0 |
| Accessibility | 8.1 |
| WPO | 8.3 |
| Responsive | 8.1 |
| Markup/Meta-data | 8.0 local |

Weighted overall: **7.84**. Design and Creativity remain below 8.0; public
discovery is unscored. The earlier editor-first 8.20 score does not apply to
this upload-first revision. The [full review](rebrand-review.md) records evidence
and remaining improvements: clearer Fit/100%/pan guidance, tighter proof/upload
alignment, phone processing reassurance, and a real difficult-edge model example.
