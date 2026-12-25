# What it is: experiment (#7356 review): the repaired surface weights, minus the bones that the stored volume weights rule
#   out at a point (volume share under the drop limit; ramp up to 0.05). Solves nothing. Must never: be taken for a method.
import os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replay_core as R
RAMP = 0.05


def compute_weights(mesh_obj, arm_obj, options=None):
    case = sys.argv[sys.argv.index("--case") + 1]; real = np.load
    a, b = (real(os.path.join(R.RES, m, case + ".npz")) for m in ("repaired_centre", "volume_weights_measure"))
    n = int(max(a["vi"].max(), b["vi"].max())) + 1; k = int(max(a["bi"].max(), b["bi"].max())) + 1
    x, y = np.zeros((n, k), np.float32), np.zeros((n, k), np.float32); x[a["vi"], a["bi"]] = a["w"]; y[b["vi"], b["bi"]] = b["w"]
    z = x * (np.minimum(y / RAMP, 1) if RAMP else (y > 0)); empty = z.sum(1) < 0.05 * np.maximum(x.sum(1), 1e-9); z[empty] = x[empty]
    vi, bi = np.nonzero(z); mixed = dict(vi=vi, bi=bi, w=z[vi, bi])
    np.load = lambda p, *q, **o: mixed if "repaired_centre" in str(p) else real(p, *q, **o)
    try:
        return R.run("repaired_centre", 0, mesh_obj, arm_obj)
    finally:
        np.load = real
