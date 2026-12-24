# What it is: the clothes option (issue #7356): one body against copied weights on the dressed and shell cases,
#   judged by how much cloth goes under the skin when posed.
# Must never: save .blend files.
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "bench"))
from common import *
import draw
from mathutils.bvhtree import BVHTree
from benchlib import cases as C, skeleton as SK, poses as PS, metrics as M

CASE = sys.argv[sys.argv.index("--") + 1]
PICS = os.path.join(ROOT, "pics")
POSES = ["elbow90", "knee90", "arm_up90", "arm_forward90", "arm_down90", "hip90", "spine_bend90",
         "spine_twist90", "neck45", "stress_crouch"]


def main():
    case = C.load(CASE)
    bones = case["bones"]
    names = [b["name"] for b in bones]
    pieces = case["pieces"]
    co = [p.co for p in pieces]
    counts = [len(p) for p in co]
    body_tris = np.array([(f[0], f[i], f[i + 1]) for f in pieces[0].faces for i in range(1, len(f) - 1)])
    cloth = [p.name for p in pieces[1:] if "eye" not in p.name]
    all_co = np.vstack(co)
    n0 = counts[0]
    poses = PS.usable(PS.poses_for(case["kind"]), bones)

    def build():
        reset()
        arm = SK.build_armature(bones)
        return arm, [mesh(p.name, p.co, p.faces) for p in pieces]

    def signed(skin, points):
        tree = BVHTree.FromPolygons(skin.tolist(), body_tris.tolist())
        out = np.zeros(len(points))
        for i, q in enumerate(points):
            hit, normal, _, dist = tree.find_nearest(Vector(q))
            out[i] = dist if (Vector(q) - hit).dot(normal) >= 0 else -dist
        return out

    rest_gap = signed(all_co[:n0], all_co[n0:])
    over = (rest_gap > 0.001) & (rest_gap < 0.06)          # cloth lying just over the skin

    out = {"case": CASE, "cloth": cloth, "cloth_points": int(len(all_co) - n0), "cloth_points_over_skin": int(over.sum())}
    results = {}
    arm, meshes = build()
    t = auto_weights(meshes, arm)
    results["today"] = (normalised(read_weights(meshes, names)), t)
    for label, opt in (("one body", {}), ("copy from skin", {"clothes": cloth})):
        arm, meshes = build()
        res = ring_heat.compute_weights(meshes, arm, opt)
        results[label] = (normalised(read_weights(meshes, names)), res["seconds"])
    body_alone = None
    for label, (w, seconds) in results.items():
        vi, bi = np.nonzero(w > 0)
        sparse = (vi, bi, w[vi, bi].astype(float))
        row = {"seconds": seconds, "without_weight": int((w.sum(1) < 0.5).sum()), "poses": {}}
        total = 0
        for name in POSES:
            if name not in poses:
                continue
            posed = PS.skin(all_co, sparse, PS.transforms(bones, poses[name], 1.0))
            gap = signed(posed[:n0], posed[n0:])
            under = over & (gap < -0.001)
            row["poses"][name] = {"under_skin_points": int(under.sum()),
                                  "under_skin_mean_mm": float(-gap[under].mean() * 1000) if under.any() else 0.0}
            total += int(under.sum())
        row["under_skin_total"] = total
        out[label] = row
    a, b = results["one body"][0], results["copy from skin"][0]
    out["skin_change_one_body_vs_skin_alone_max"] = float(np.abs(a[:n0] - b[:n0]).max())
    out["skin_points_changed_over_10pct"] = int((np.abs(a[:n0] - b[:n0]).sum(1) / 2 > 0.1).sum())
    out["cloth_points_differing_over_10pct"] = int((np.abs(a[n0:] - b[n0:]).sum(1) / 2 > 0.1).sum())
    save_json("clothes_%s.json" % CASE, out)
    print(json.dumps(out, default=float))


main()
