# Verification

Cutout now opens with a simple upload, drop or paste flow. A valid file starts
processing automatically, and the result opens with PNG download first. Model
and refinement settings remain available inside Options. This replaces the
earlier editor-first design; its old score is not carried forward.

On 3 December 2026, a fresh independent critic assessed all **118 current
screenshots** across upload, guide, real 404 and actual image workflows.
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
| Responsive Design | 8.1 |
| Markup/Meta-data | 8.0 local |

Weighted critic overall: **7.84**. Eight areas reach 8.0 for the local app;
Design and Creativity remain below the requested threshold. Public SEO and
social-crawler behavior are unscored because no public service is deployed.
GitHub publication does not establish a public application deployment.
See the [independent scorecard](evaluation/2026-12-03/rebrand-review.md) for
evidence, calibration limits and concrete remaining refinements.

Throttled phone LCP was 1,280 ms for upload, 1,376 ms for the guide and 604 ms
for the 404. CLS was 0.022, 0 and 0.001. All page reports have zero axe
violations, visible keyboard focus, no overflow or undersized targets, and
complete reduced motion. The HTML audit has zero FAIL and WARN findings.
These are synthetic local checks, not physical-device field evidence.

All **37 Python tests pass**. Browser checks exercised file selection, drops
outside the upload panel, automatic API processing, invalid/oversized/multiple
file recovery, example/edge inspection and actual desktop/phone PNG downloads.
Keyboard paste used a synthetic ClipboardEvent; Paste image used a mocked
ClipboardItem read and denied-access fallback. The OS clipboard was untouched.

The sample PNG is 1280 × 856, 751,517 bytes. The model and inference algorithm
were unchanged by this rebrand. The extracted renamed hosting archive passed
its actual Waitress/Fast-model smoke check on Windows. Docker and a public
HTTPS deployment remain unverified. See [HOSTING.md](HOSTING.md) and the
[dated verification report](evaluation/2026-12-03/rebrand.md).
