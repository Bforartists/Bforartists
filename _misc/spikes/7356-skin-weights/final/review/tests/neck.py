# What it is: the neck ring of the female body and the tongue rings of the head, delivered and patched (#7356 review):
#   what the artist sees after a drag, after a second drag elsewhere, and in the reply of a new run. Must never: save files.
import os, sys
REV = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FINAL = os.path.dirname(REV); impl, case, first, second = sys.argv[sys.argv.index("--") + 1:]
sys.path.insert(0, os.path.join(FINAL, "methods") if impl == "final" else os.path.join(FINAL, "methods")); import controls, volume_weights as VW
sys.path.insert(1, os.path.join(FINAL, "..", "bench")); sys.path.insert(2, os.path.join(FINAL, "tests"))
import numpy as np, warnings; warnings.simplefilter("ignore"); np.seterr(all="ignore")
from benchlib import cases as C
import worker_shim
arm, ms = worker_shim.scene(C.load(case)); s = controls.Session(ms, arm, VW.DEFAULTS); w = s.weights()
for n in (first, second):
    j = next(q for q in s.joints if q["name"] == n); i = s.drag(n, 2 * j["body"]); v = s.weights(); c = np.abs(v - w).sum(1) / 2; w = v
    print(impl, case, "drag", n, "to 2x: rounds %d, points moved over 0.1: %d, largest %.3f, %.1f s, warnings %s" % (i["iterations"], (c > .1).sum(), c.max(), i["total_s"], s.warnings), flush=True)
r = VW.compute_weights(ms if len(ms) > 1 else ms[0], arm); z = controls.read_groups(ms, s.names); print(impl, case, "new run: ok", r["ok"], "rings kept", r["rings_kept_names"], "against the drag: largest %.3f" % np.abs(z - w).max(), "| warnings", r["warnings"], flush=True)
