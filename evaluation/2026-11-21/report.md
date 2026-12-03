# Cutout Bench background-removal evaluation

Local coverage was **27/27** original RGB photos. Verified remove.bg free-preview coverage was **3/27**, including 3/18 development photos and 0/9 validation photos.

Fine detail closed the gap on the flower (GT01). The detail model had cut away part of an overlapping blossom. Restoring the missing foreground improved both whole-image and edge error against remove.bg on that example. **GT01 guided this fix**, so that win is a development result. The twig ball (GT02) and red-haired portrait (GT03) still favored remove.bg on both metrics. The live editor's GT01 download matched the scored alpha byte for byte. [Visual comparison](comparison.png) · [All 27 Fine detail alpha masks](fine-detail-alphas.zip)

The missing remove.bg previews are GT04, GT05, GT06, GT07, GT08, GT09, GT10, GT11, GT12, GT13, GT14, GT15, GT16, GT17, GT18, GT19, GT20, GT21, GT22, GT23, GT24, GT25, GT26, GT27.

GT01–GT18 form the development group. GT19–GT27 form the nine-subject validation group for this iteration. The previous project evaluation had already used this same public training collection. Both local modes received original photographs, without target masks or trimaps. Whole-image and boundary MAE are absolute alpha error on a 0–1 scale, macro-averaged with equal weight per image. A lower error wins. Ties use equal unrounded scores. The boundary includes fractional alpha and a four-pixel neighborhood of opacity transitions. [Rhemann et al. dataset](https://static.alphamatting.com/datasets.html)

## Native-resolution local scores

Each local alpha is compared with the published reference at the original dimensions. [Per-image native scores](native-scores.csv)

Fine detail scores use saved eight-bit alpha predictions. The 18 development masks came from actual model inferences with the frozen production alpha calculation. For the nine reserved subjects, inference used each original image and the same restoration rule. Per-image runtime for full-color rendering is measured separately. The Fine detail hashes in the score files identify the saved grayscale PNGs.

The exporter matched native alpha byte for byte against integrated full-color RGBA results for GT19, GT20, GT21. The native CSV includes SHA-256 hashes of those RGBA files.

| Subjects | N | Method | Whole-image MAE | Boundary MAE |
| --- | ---: | --- | ---: | ---: |
| All measured | 27 | Fast (shipped) | 0.079836 | 0.160507 |
| All measured | 27 | Fine detail | 0.023830 | 0.080653 |
| Development | 18 | Fast (shipped) | 0.063267 | 0.154462 |
| Development | 18 | Fine detail | 0.014614 | 0.064321 |
| Validation | 9 | Fast (shipped) | 0.112975 | 0.172597 |
| Validation | 9 | Fine detail | 0.042261 | 0.113316 |

| Subjects | Comparison | Metric | Wins | Losses | Ties |
| --- | --- | --- | ---: | ---: | ---: |
| All measured | Fine detail vs Fast (shipped) | Whole-image MAE | 25 | 2 | 0 |
| All measured | Fine detail vs Fast (shipped) | Boundary MAE | 25 | 2 | 0 |
| Development | Fine detail vs Fast (shipped) | Whole-image MAE | 17 | 1 | 0 |
| Development | Fine detail vs Fast (shipped) | Boundary MAE | 17 | 1 | 0 |
| Validation | Fine detail vs Fast (shipped) | Whole-image MAE | 8 | 1 | 0 |
| Validation | Fine detail vs Fast (shipped) | Boundary MAE | 8 | 1 | 0 |

### Largest native Fine detail errors

- **Whole-image MAE** — GT26 (0.167766), GT21 (0.090966), GT07 (0.083269).
- **Boundary MAE** — GT26 (0.397274), GT25 (0.216158), GT07 (0.128811).

## Paired remove.bg preview scores

Only the 3 verified pairs enter the tables below. Each external alpha stays on its downloaded grid. The local and reference alphas are area-resampled to those dimensions, and the boundary is recomputed there. [Per-image paired scores](paired-scores.csv) · [Original downloaded previews and manifest](removebg-previews.zip)

| Subjects | N | Method | Whole-image MAE | Boundary MAE |
| --- | ---: | --- | ---: | ---: |
| All measured | 3 | Fast (shipped) | 0.016952 | 0.067790 |
| All measured | 3 | Fine detail | 0.008013 | 0.037443 |
| All measured | 3 | remove.bg | 0.007377 | 0.038561 |
| Development | 3 | Fast (shipped) | 0.016952 | 0.067790 |
| Development | 3 | Fine detail | 0.008013 | 0.037443 |
| Development | 3 | remove.bg | 0.007377 | 0.038561 |

| Subjects | Comparison | Metric | Wins | Losses | Ties |
| --- | --- | --- | ---: | ---: | ---: |
| All measured | Fine detail vs Fast (shipped) | Whole-image MAE | 3 | 0 | 0 |
| All measured | Fine detail vs Fast (shipped) | Boundary MAE | 3 | 0 | 0 |
| All measured | Fine detail vs remove.bg | Whole-image MAE | 1 | 2 | 0 |
| All measured | Fine detail vs remove.bg | Boundary MAE | 1 | 2 | 0 |
| All measured | Fast (shipped) vs remove.bg | Whole-image MAE | 0 | 3 | 0 |
| All measured | Fast (shipped) vs remove.bg | Boundary MAE | 0 | 3 | 0 |
| Development | Fine detail vs Fast (shipped) | Whole-image MAE | 3 | 0 | 0 |
| Development | Fine detail vs Fast (shipped) | Boundary MAE | 3 | 0 | 0 |
| Development | Fine detail vs remove.bg | Whole-image MAE | 1 | 2 | 0 |
| Development | Fine detail vs remove.bg | Boundary MAE | 1 | 2 | 0 |
| Development | Fast (shipped) vs remove.bg | Whole-image MAE | 0 | 3 | 0 |
| Development | Fast (shipped) vs remove.bg | Boundary MAE | 0 | 3 | 0 |

### Gaps to remove.bg

Signed gaps subtract remove.bg MAE from local MAE. A positive value means the local model had more error. The change column subtracts the Fine detail gap from the Fast gap. A positive change means the local error fell.

| Subjects | Metric | Fast gap | Fine detail gap | Change |
| --- | --- | ---: | ---: | ---: |
| All measured | Whole-image MAE | +0.009575 | +0.000636 | +0.008939 |
| All measured | Boundary MAE | +0.029228 | -0.001119 | +0.030347 |
| Development | Whole-image MAE | +0.009575 | +0.000636 | +0.008939 |
| Development | Boundary MAE | +0.029228 | -0.001119 | +0.030347 |

A closed deficit means Fast had more error than remove.bg on that photo and Fine detail equaled or beat remove.bg. A narrowed deficit remains positive.

| Metric | Initial deficits | Closed | Narrowed | Unchanged or wider | New deficits |
| --- | ---: | ---: | ---: | ---: | ---: |
| Whole-image MAE | 3 | 1 | 2 | 0 | 0 |
| Boundary MAE | 3 | 1 | 2 | 0 | 0 |

### Hardest remaining paired cases

Each list ranks the largest positive Fine detail gaps to remove.bg on the measured subset.

- **Whole-image MAE** — GT03 (+0.001327), GT02 (+0.000809)
- **Boundary MAE** — GT02 (+0.002023), GT03 (+0.001311)

## Files and provenance

The two CSVs include per-image scores and SHA-256 hashes. The ZIP preserves the downloaded remove.bg PNG bytes and a manifest containing the acquisition source, filenames, mode, dimensions, and input/output hashes. All scores were checked against the saved alphas and published ground truth before export. [remove.bg upload](https://www.remove.bg/upload)
