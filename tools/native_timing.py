"""Measure the retained Python engines on the same original PNGs."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import platform
import statistics
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PIL import Image
import onnxruntime
from engine import remove_background
from export_png import encode_png

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--inputs', type=Path, required=True)
parser.add_argument('--out', type=Path, required=True)
parser.add_argument('--rounds', type=int, default=2)
args = parser.parse_args()
sources = {f'GT{i:02d}.png': (args.inputs / f'GT{i:02d}.png').read_bytes() for i in [1,2,3]}
report = dict(python=platform.python_version(), runtime=onnxruntime.__version__, rows=[], warmup=[])
def run(data, model):
    start = perf_counter()
    with Image.open(io.BytesIO(data)) as source:
        result = remove_background(source, model=model, refine=True)
        output = encode_png(result)
    return (perf_counter() - start) * 1000, hashlib.sha256(output).hexdigest()
for model in ['fast','detail']:
    warmup, _ = run(sources['GT01.png'], model)
    report['warmup'].append(dict(model=model, ms=warmup))
    for repeat in range(args.rounds):
        for name,data in sources.items():
            ms,digest=run(data,model)
            row=dict(model=model,image=name,repeat=repeat,ms=ms,sha256=digest)
            report['rows'].append(row)
            args.out.write_text(json.dumps(report,indent=2),encoding='utf-8')
            print(json.dumps(row),flush=True)
report['medians'] = {model: statistics.median(r['ms'] for r in report['rows'] if r['model']==model) for model in ['fast','detail']}
args.out.write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report['medians']),flush=True)
