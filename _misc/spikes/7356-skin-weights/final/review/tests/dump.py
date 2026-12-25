# What it is: runs one implementation on bench cases and stores its weights (#7356 review). One implementation per
#   process, so that no module can come from the wrong folder. Must never: save .blend files.
# usage: dump.py <walls|final|patched> <tag> <options json> <cases,comma>
import os, sys, json
REV = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FINAL = os.path.dirname(REV); TOP = os.path.dirname(FINAL)
impl, tag, options, cases = sys.argv[sys.argv.index("--") + 1:]
folder = {"walls": os.path.join(TOP, "walls", "methods"), "final": os.path.join(FINAL, "methods"), "patched": os.path.join(FINAL, "methods")}[impl]
sys.path.insert(0, folder)
import volume_heat
if impl == "walls":
    run = volume_heat.compute_weights
else:
    import volume_weights
    run = volume_weights.compute_weights
assert os.path.normcase(os.path.dirname(volume_heat.__file__)) == os.path.normcase(folder)
sys.path.insert(1, os.path.join(FINAL, "..", "bench")); sys.path.insert(2, os.path.join(FINAL, "tests"))
import bpy, numpy as np
from benchlib import cases as C
import worker_shim
for name in cases.split(","):
    arm, meshes = worker_shim.scene(C.load(name))
    r = run(meshes[0] if len(meshes) == 1 else meshes, arm, json.loads(options))
    names = [b.name for b in arm.data.bones if b.use_deform]
    rows = []
    for ob in meshes:
        col = {g.index: names.index(g.name) for g in ob.vertex_groups if g.name in names}
        w = np.zeros((len(ob.data.vertices), len(names)), np.float32)
        for v in ob.data.vertices:
            for g in v.groups:
                if g.group in col: w[v.index, col[g.group]] = g.weight
        rows.append(w)
    np.savez_compressed(os.path.join(REV, "tmp", "%s__%s.npz" % (tag, name)), w=np.concatenate(rows))
    print("R", impl, tag, name, r.get("path"), "kept", r.get("rings_kept"), "%.1f s" % r["seconds"], "crossing", (r.get("crossing") or {}).get("places"), flush=True)
