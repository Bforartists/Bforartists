# What it is: does the merged method give the walls prototype's weights when no control is used (issue #7356)?
#   Core path and forced controls path, on bench2 cases. Must never: save .blend files.
import os, sys, importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOP = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, "methods"))
import volume_weights, volume_heat, controls
sys.path.insert(1, os.path.join(TOP, "bench"))
import bpy, numpy as np, json
from benchlib import cases as C, skeleton as SK
import worker_shim

WALLS = dict(solid_rule="centre", core=0.5, tie=100.0, surface_walls=True, skeleton_walls=False, wall_eps=0.02, orient=True)


def load_walls():
    """The reviewed walls modules under their own names, so that both versions live in one process."""
    mine = {n: sys.modules.pop(n) for n in list(sys.modules) if n.startswith("vh_") or n == "volume_heat"}
    path = os.path.join(TOP, "walls", "methods")
    sys.path.insert(0, path)
    mod = importlib.import_module("volume_heat")
    assert os.path.dirname(mod.__file__) == path
    sys.path.remove(path)
    for n in list(sys.modules):
        if n.startswith("vh_") or n == "volume_heat":
            sys.modules.pop(n)
    sys.modules.update(mine)
    return mod


def weights(meshes, names):
    return controls.read_groups(meshes, names)


walls = load_walls()
for name in sys.argv[sys.argv.index("--") + 1:]:
    got, seen = {}, {}
    for how in ("walls", "merged", "controls"):
        arm, meshes = worker_shim.scene(C.load(name))
        names = [b.name for b in arm.data.bones if b.use_deform]
        ms = meshes[0] if len(meshes) == 1 else meshes
        if how == "walls":
            r = walls.compute_weights(ms, arm, WALLS)
        else:
            r = volume_weights.compute_weights(ms, arm, dict(session=how == "controls", radii=os.environ.get("RADII", "auto")))
        got[how] = weights(meshes, names)
        seen[how] = (r.get("path"), r.get("rings_kept"), r.get("joints"), r.get("warnings"))
    d = {k: np.abs(got[k] - got["walls"]) for k in ("merged", "controls")}
    print("R", json.dumps(dict(case=name, points=len(got["walls"]),
          **{k + "_max": float(v.max()) for k, v in d.items()},
          **{k + "_over_0.001": int((v.max(1) > 0.001).sum()) for k, v in d.items()},
          path=seen["merged"][0], rings_kept=seen["merged"][1], joints=seen["merged"][2], warnings=seen["merged"][3])), flush=True)
