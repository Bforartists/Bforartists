# Issue #7356: today's operator on real characters at seven sizes, compared with their own size.
# Must never: save or modify any test file.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

SIZES = [1, 0.001, 0.01, 0.1, 10, 100, 1000]
SUBJECTS = ["biped_light", "biped_heavy", "hand_realistic", "quad_dog", "head_stylized"]
join = "--join" in sys.argv


def tri_cross(objs):
    out = []
    for o in objs:
        me = o.data
        me.calc_loop_triangles()
        co = np.array([(o.matrix_world @ v.co)[:] for v in me.vertices])
        t = np.array([lt.vertices for lt in me.loop_triangles])
        out.append(np.linalg.norm(np.cross(co[t[:, 1]] - co[t[:, 0]], co[t[:, 2]] - co[t[:, 0]]), axis=1))
    return np.concatenate(out)


out = {}
for subj in SUBJECTS:
    ref = None
    for s in SIZES:
        objs, arm = load_subject(subj, join)
        if s != 1:
            scale_scene(objs + [arm], s)
        cr = tri_cross(objs)
        print("@@CASE", subj, s, flush=True)
        Ws, dt = native(objs, arm)
        W = np.vstack(Ws)
        ref = W if ref is None else ref
        pts = np.vstack([[(o.matrix_world @ v.co)[:] for v in o.data.vertices] for o in objs])
        r = dict(objects=len(objs), verts=len(W), bones=W.shape[1], unweighted=unweighted(W),
                 per_object_unweighted=[unweighted(w) for w in Ws], seconds=round(dt, 3),
                 diff_to_size1=diff(W, ref), dim=round(float(np.ptp(pts, axis=0).max()) / s, 3),
                 cross_min=float(cr.min() / s / s), cross_median=float(np.median(cr) / s / s),
                 tris=len(cr), dropped=int((cr <= 1.19e-7).sum()))
        out.setdefault(subj, {})[str(s)] = r
        print("@@R", subj, s, r, flush=True)
save_json("sweep_join.json" if join else "sweep.json", out)
