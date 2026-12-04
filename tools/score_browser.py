"""Score saved browser PNGs on the original alpha-matting training images."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import statistics
import sys
from zipfile import ZipFile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from benchmark import ALPHA_DIGEST, validate_archive, score, truth_on_grid, on_grid

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--run', type=Path, required=True)
parser.add_argument('--inputs', type=Path, required=True)
parser.add_argument('--truth', type=Path, required=True)
parser.add_argument('--removebg', type=Path)
parser.add_argument('--removebg-manifest', type=Path)
args = parser.parse_args()
validate_archive(args.truth, ALPHA_DIGEST)
meta = json.loads((args.run / 'results.json').read_text(encoding='utf-8'))
with (ROOT / 'evaluation/2026-11-21/native-scores.csv').open(encoding='utf-8') as file:
    old = {row['image']: row for row in csv.DictReader(file)}
pairs = {}
if args.removebg:
    if not args.removebg_manifest:
        parser.error('--removebg requires its original --removebg-manifest')
    pairs = {row['file']: row for row in json.loads(args.removebg_manifest.read_text())['results']}
rows = []
with ZipFile(args.truth) as truthzip:
    for result in meta['results']:
        name = result['image']
        source_hash = hashlib.sha256((args.inputs / name).read_bytes()).hexdigest()
        assert source_hash == result['sourceSha256'] == old[name]['source_sha256']
        file = args.run / name
        assert hashlib.sha256(file.read_bytes()).hexdigest() == result['outputSha256']
        with Image.open(file) as image:
            alpha = image.convert('RGBA').getchannel('A')
        gt = Image.open(io.BytesIO(truthzip.read(name))).convert('L')
        assert alpha.size == gt.size
        truth, edge = truth_on_grid(gt, alpha.size)
        mae, be = score(alpha, truth, edge)
        row = dict(image=name, group=old[name]['split'], browser_mae=mae, browser_edge=be,
                   fast_mae=float(old[name]['fast_mae']), fast_edge=float(old[name]['fast_edge']),
                   old_detail_mae=float(old[name]['detail_mae']), old_detail_edge=float(old[name]['detail_edge']),
                   total_ms=result['totalMs'], inference_ms=result.get('inferenceMs', 0),
                   sha256=result['outputSha256'])
        if name in pairs:
            pair = args.removebg / name
            assert pairs[name]['source_sha256'] == source_hash
            assert hashlib.sha256(pair.read_bytes()).hexdigest() == pairs[name]['sha256']
            with Image.open(pair) as image:
                ext = image.convert('RGBA').getchannel('A')
            t, b = truth_on_grid(gt, ext.size)
            a, e = score(on_grid(alpha, ext.size), t, b)
            x, y = score(ext, t, b)
            row.update(paired_mae=a, paired_edge=e, removebg_mae=x, removebg_edge=y)
        rows.append(row)
keys = list(dict.fromkeys(key for row in rows for key in row))
with (args.run / 'scores.csv').open('w', newline='', encoding='utf-8') as file:
    writer = csv.DictWriter(file, fieldnames=keys)
    writer.writeheader()
    writer.writerows(rows)
summary = {}
for group in ['all', 'development', 'validation']:
    selected = [r for r in rows if group == 'all' or r['group'] == group]
    if selected:
        summary[group] = dict(n=len(selected), **{key: statistics.mean(r[key] for r in selected)
                             for key in ['browser_mae','browser_edge','fast_mae','fast_edge','old_detail_mae','old_detail_edge']})
summary['wins_vs_fast'] = {metric: sum(r['browser_'+metric] < r['fast_'+metric] for r in rows) for metric in ['mae','edge']}
paired = [r for r in rows if 'paired_mae' in r]
if paired:
    summary['removebg_historical'] = dict(n=len(paired), **{key: statistics.mean(r[key] for r in paired)
        for key in ['paired_mae','paired_edge','removebg_mae','removebg_edge']},
        wins_mae=sum(r['paired_mae'] < r['removebg_mae'] for r in paired),
        wins_edge=sum(r['paired_edge'] < r['removebg_edge'] for r in paired))
summary['cold_total_ms'] = rows[0]['total_ms']
if len(rows) > 1:
    summary['warm_total_median_ms'] = statistics.median(r['total_ms'] for r in rows[1:])
(args.run / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
print(json.dumps(summary, indent=2))
