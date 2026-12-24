# What it is: a ring dragged up and down without going back in between, against a full solve from nothing, and cut +
#   protect together with a drag (#7356 review). Must never: save files. usage: ringseq.py <final|patched> <case> <joints>
import os, sys
REV = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FINAL = os.path.dirname(REV)
impl, case, joints = sys.argv[sys.argv.index("--") + 1:]
sys.path.insert(0, os.path.join(FINAL, "methods") if impl == "final" else os.path.join(FINAL, "methods"))
import controls, volume_weights as VW
sys.path.insert(1, os.path.join(FINAL, "..", "bench")); sys.path.insert(2, os.path.join(FINAL, "tests"))
import numpy as np
from benchlib import cases as C
import worker_shim
arm, ms = worker_shim.scene(C.load(case)); s = controls.Session(ms, arm, VW.DEFAULTS); w0 = s.weights()
def full():
    f, r = s.field.copy(), s.released; s.resolve(warm=False); w = s.weights(); s.field, s.released = f, r; return w
def width(j):     # blend between the two bones of the joint, in cubes^3 per body radius^3
    p, q = s.field[:, j["parent"]], s.field[:, j["child"]]; near = np.linalg.norm(s.centres - j["centre"], axis=1) < 8 * j["body"]
    return float((4 * p * q / np.maximum(p + q, 1e-9))[near].sum() * s.h**3 / (np.pi * j["body"]**3))
for n in joints.split(","):
    j = next(x for x in s.joints if x["name"] == n); row = []
    for f in (1.5, 3, .3, 2, .5, 1):
        i = s.drag(n, f * j["body"]); d = np.abs(s.weights() - full()).max(); row.append("x%g blend %.2f diff %.4f %.2fs" % (f, width(j), d, i["total_s"]))
    print(impl, case, n, "|", " | ".join(row), "| back to start within %.4f" % np.abs(s.weights() - w0).max(), flush=True)
