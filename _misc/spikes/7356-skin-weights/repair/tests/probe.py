# Issue #7356: why do weights change with size where nothing is dropped? Exact (power of two)
# factors against decimal ones, and a tiny nudge at the same size. Read-only.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from mathutils import Matrix, Vector

out = {}
for subj in ["quad_dog", "hand_realistic", "biped_light"]:
    ref = None
    for label, s, nudge in [("size1", 1, 0), ("again", 1, 0), ("x2", 2, 0), ("x8", 8, 0), ("x1024", 1024, 0),
                            ("x10", 10, 0), ("moved", 1, 1.0), ("nudge", 1, -1)]:
        objs, arm = load_subject(subj)
        if s != 1:
            scale_scene(objs + [arm], s)
        if nudge == 1.0:  # the whole set-up moved, nothing else
            for o in objs + [arm]:
                o.matrix_world = Matrix.Translation((10, 7, 3)) @ o.matrix_world
            bpy.context.view_layer.update()
        if nudge == -1:  # mesh points moved by about one millionth of the size
            rng = np.random.default_rng(1)
            for o in objs:
                for v in o.data.vertices:
                    v.co += Vector(rng.normal(0, 1e-6, 3))
        W = np.vstack(native(objs, arm)[0])
        ref = W if ref is None else ref
        d = np.abs(W - ref).max(axis=1)
        r = dict(max=float(d.max()), mean=float(d.mean()), over01=int((d > 0.01).sum()),
                 over10=int((d > 0.1).sum()), verts=len(d))
        out.setdefault(subj, {})[label] = r
        print("@@R", subj, label, r, flush=True)
save_json("probe.json", out)
