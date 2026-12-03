# Verification

On 3 December 2026, a fresh independent reviewer assessed all 125 supplied
desktop, phone, keyboard, hover, reduced-motion and actual workflow PNGs.
This is a rubric-based estimate, not an Awwwards award or affiliation.

| Area | Score |
| --- | ---: |
| Design | 8.0 |
| Usability | 8.5 |
| Creativity | 8.0 |
| Content | 8.5 |
| Semantics/SEO | 7.5 |
| Animations/Transitions | 8.0 |
| Accessibility | 8.5 |
| WPO | 8.5 |
| Responsive Design | 8.5 |
| Markup/Meta-data | 8.0 |

Weighted overall: **8.20**. Nine of ten areas reach 8; public SEO remains
unverified. Public-origin configuration passes WSGI tests, but no public
deployment exists. GitHub publication does not close that deployment gap.

The reviewed phone simulation used 4× CPU slowdown, 150 ms latency and 1.6 Mbps
downstream. LCP was 2,188 ms for the editor, 820 ms for the guide, and 624 ms for
the real 404. CLS was 0.004, 0 and 0.001. Reports have zero axe violations,
visible focus, no overflow, no undersized targets, and complete reduced motion.
These are synthetic local measurements, not physical-device field evidence.

All **37 Python tests pass**. Actual desktop and phone workflows cover invalid
image recovery, processing, alpha matte, centered native-pixel zoom, both image
extremes, guide proof tabs, the marked guide-to-editor edge, and PNG download.
The final 1280 × 856 sample PNG is 751,517 bytes; alpha and every visible pixel
are identical to the preceding export. Fully transparent RGB is cleared.

The extracted hosting archive was exercised with its actual Waitress entrypoint
and Fast model on Windows. Docker remains unbuilt because Docker is unavailable
in the workspace. See [HOSTING.md](HOSTING.md) for setup and remaining deployment
checks, and [the dated report](evaluation/2026-12-03/report.md) for scope.
