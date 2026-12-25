# What it is: shared set-up of the review tests: loads the method under test and the prototype's shape helpers (#7356).
# Must never: write into the prototype's folders or save .blend files.
import os, sys, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get("VH_METHODS", os.path.join(HERE, "..", "..", "methods")))
import volume_heat as vh          # cached first, so the prototype's helpers reuse this copy
import vh_cubes, vh_graph, vh_solve, vh_transfer
sys.path.insert(0, os.path.join(HERE, "..", "..", "tests"))
import numpy as np
import bpy
sys.argv = sys.argv if "--" in sys.argv else sys.argv + ["--"]
ARGS = sys.argv[sys.argv.index("--") + 1:]
_keep = sys.argv; sys.argv = ["x", "--", "x", "volume"]
import common as C, characters, metrics, draw
sys.argv = _keep
EXTRA = json.loads(os.environ.get("VH_OPT", "{}"))
OUT = os.path.join(HERE, "..", "out")

def solve(obs, arm, **o):
    r = vh.compute_weights(obs, arm, dict({"keep": True, "write": False, **EXTRA}, **o))
    return r, r["_data"]

def diff(a, b):
    """Per point: largest change of one weight, and total change (0..1 = share of weight that moved)."""
    d = np.abs(a - b)
    m, t = d.max(1), d.sum(1) / 2
    return dict(over01=round(100 * float((m > .1).mean()), 1), over05=round(100 * float((m > .05).mean()), 1),
                max=round(float(m.max()), 3), moved_mean=round(100 * float(t.mean()), 2))
