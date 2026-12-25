# Issue #7356: which shapes and sizes make today's automatic weights fail. Read-only measurement.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import shapes

SIZES = [0.001, 0.01, 0.1, 1, 10, 100, 1000]
out = {}
for name in shapes.CASES:
    ref = None
    for s in [1] + [x for x in SIZES if x != 1]:
        clear()
        m, a = shapes.build(name, s)
        print("@@CASE", name, s, flush=True)
        (W,), dt = native([m], a)
        ref = W if ref is None else ref
        r = dict(verts=len(W), unweighted=unweighted(W), diff_to_size1=diff(W, ref))
        out.setdefault(name, {})[str(s)] = r
        print("@@R", name, s, r, flush=True)
save_json("causes.json", out)
