# Refinement performance check — 30 November 2026

The existing Fast pipeline was compared with the same pipeline after changing the
edge-refinement integral images from float64 to exact uint32 accumulators. Tiles
including halos are bounded at 512 × 512, so their maximum 8-bit color sum fits
in uint32. Both versions ran on this Windows machine with the same installed
Python environment, model weights, images, and warmed ONNX session. Timing excludes
PNG encoding, HTTP transfer, and model initialization. These are local timings,
not a comparison against remove.bg.

Five inputs were used: the bundled 1280 × 856 citrus sample and GT01, GT02,
GT03, and GT19 from the alpha-matting training set. In an alternating-order test,
20 runs of refinement took 5.3905 seconds before and 4.0352 seconds after
(1.34× throughput). The alpha and foreground RGB were byte-identical for every
pair. In a second alternating-order test, ten complete warm Fast processing runs
took 5.9729 seconds before and 5.3772 seconds after (1.11× throughput); their
RGBA pixels were byte-identical. This small, single-machine experiment does not
predict the speedup on every image or device.

The earlier [quality evaluation](../2026-11-21/report.md) compared Fine detail
with three remove.bg previews; the local result won one of the three paired
images. It does not establish overall superiority, and this performance change
does not change the segmentation model or establish better quality.

REA observed the public upload page offering upload, drop and paste in controlled
replay (`ev_c9443b4fb37e0bd3d1bd893a20f3b5b6bbf293d8deb11f3db3af478bc1a6aa12`).
REA also ran the local sample, waited for processing, and selected the cutout
view (`ev_abae66f405ec94ff187fff19f85e49cdb1257782d8988ad7709b7f4dc9fec1d7`).
These observations do not reveal remove.bg's server-side model or establish a
head-to-head latency comparison.
