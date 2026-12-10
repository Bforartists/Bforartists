"""Which drag targets lie inside the body mesh at rest? (tester-style 12 targets regenerated with the tester's seed, and the review's targets)"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/review/scripts"))
from variants import *
from mathutils.bvhtree import BVHTree
dg = bpy.context.evaluated_depsgraph_get(); ob = mesh_obs()[0]
bvh = BVHTree.FromObject(ob, dg)
def inside(p):
    p = Vector(p); hits = 0; o = p.copy(); d = Vector((0.0123, 0.9876, 0.1)).normalized()
    while True:
        loc, n, i, dist = bvh.ray_cast(o, d)
        if loc is None: break
        hits += 1; o = loc + d * 1e-5
    loc, n, i, dist = bvh.find_nearest(p)
    return hits % 2 == 1, (p - loc).dot(n) < 0, dist
rows = []
for f in sorted(os.listdir(RV + "out")):
    if f.startswith("s1_drag_A_base") and f.endswith(".json") and "rules" not in f:
        d = json.load(open(RV + "out/" + f))
        if d["pins"] != "feet": continue
        for r in d["rows"]:
            io, io2, dist = inside(r["target_world"])
            rows.append(dict(file=f, target=r["target"], inside_by_ray=io, inside_by_normal=io2, distance_to_surface_mm=dist * 1e3))
            print("INSIDE", f, "%-36s ray %s normal %s surface %.0f mm" % (r["target"], io, io2, dist * 1e3))
dump(RV + "out/s9_inside_A.json", rows)
