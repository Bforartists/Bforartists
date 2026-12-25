# Issue #7356: does the position and size dependence come from a ray hitting its own point's faces?
# Compares today's operator with the numpy re-statement, without and with that one change.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from mathutils import Matrix
import shadow
from selfhit_arrays import arrays

SETUPS = [("own size", 1, (0, 0, 0)), ("x10", 10, (0, 0, 0)), ("x1000", 1000, (0, 0, 0)),
          ("moved 1 m", 1, (1, 0, 0)), ("moved 10 m up", 1, (0, 0, 10)), ("moved 100 m", 1, (100, 0, 0))]


out = {}
for subj in ["biped_light", "hand_realistic", "quad_dog"]:
    refs = {}
    for label, s, off in SETUPS:
        objs, arm = load_subject(subj)
        for b in arm.data.bones:
            b.bbone_segments = 1
        for o in objs + [arm]:
            o.matrix_world = Matrix.Translation(off) @ Matrix.Scale(s, 4) @ o.matrix_world
        bpy.context.view_layer.update()
        res = {"native": native(objs, arm)[0][0]}
        P, tris, root, tip = arrays(objs, arm)
        res["shadow"], blocked = shadow.heat(P, tris, root, tip)
        res["shadow_fixed"], blocked_fixed = shadow.heat(P, tris, root, tip, skip_own=True)
        r = {"rays_blocked_by_own_faces": blocked}
        for k, W in res.items():
            refs.setdefault(k, W)
            d = np.abs(W - refs[k]).max(axis=1)
            r[k] = dict(max=round(float(d.max()), 4), mean=round(float(d.mean()), 5),
                        over01=int((d > 0.01).sum()), unweighted=unweighted(W))
        d = np.abs(res["shadow"] - res["native"]).max(axis=1)
        r["shadow_vs_native"] = dict(max=round(float(d.max()), 4), mean=round(float(d.mean()), 6),
                                     over01=int((d > 0.01).sum()))
        out.setdefault(subj, {})[label] = r
        print("@@R", subj, label, r, flush=True)
save_json("selfhit.json", out)
