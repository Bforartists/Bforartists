# What it is: check that the hybrid's two inputs equal the stored bench weights on one case (issue #7356).
# Must never: save .blend files or write anything.
import os, sys
HYB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOP = os.path.dirname(HYB)
for p in (os.path.join(HYB, "methods"), os.path.join(TOP, "final", "methods"), os.path.join(TOP, "bench"),
          os.path.join(TOP, "final", "tests")):
    sys.path.append(p)
import numpy as np
from benchlib import cases as C
import worker_shim, base_repaired, hybrid_filter

name = sys.argv[sys.argv.index("--") + 1]
arm, meshes = worker_shim.scene(C.load(name))
volume, names, _ = hybrid_filter.volume_weights_of(meshes, arm, None)
base_repaired.compute_weights(list(meshes), arm)
surface = hybrid_filter.read_weights(meshes, names)
order = [b["name"] for b in C.load(name)["bones"]]
for method, mine in (("volume_weights_measure", volume), ("repaired_centre", surface)):
    z = np.load(os.path.join(TOP, "bench", "results", method, name + ".npz"))
    stored = np.zeros((len(mine), len(order)))
    stored[z["vi"], z["bi"]] = z["w"]
    print("R", name, method, "largest difference", np.abs(stored[:, [order.index(n) for n in names]] - mine).max())
