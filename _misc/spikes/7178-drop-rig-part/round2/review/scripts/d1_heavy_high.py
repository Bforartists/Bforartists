"""Diagnostic: one heavy-biped drop from the high front view (30 degrees down), arm aim: where the tube runs."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *
import tube
body = bpy.data.objects["BIPED Heavy"]
refs = json.load(open(os.path.join(RV, "tmp", "refs_biped_heavy.json")))
M = body.matrix_world
J = {k: M @ Vector(v) for k, v in refs["L"].items() if v}
dg = bpy.context.evaluated_depsgraph_get()
for el in (0, 15, 30):
    cam = PixCam(M @ Vector((0, 0, 0.9)), 0, el, "ortho")
    o, d = cam.ray_px(*cam.px_of((J["shoulder"] + J["elbow"]) / 2))
    r = tube.find_tube(dg, o, d, part="arm")
    ML = M.inverted()
    print("D1 el", el, r["ok"], r["reason"], "len %.2f" % r["length"], "root_end", r["root_end"], "tip_end", r["tip_end"], "ends_at_body", r.get("ends_at_body"))
    if r["ok"]:
        pts = [ML @ p for p in r["points"]]
        print("   first", [round(x, 3) for x in pts[0]], "last", [round(x, 3) for x in pts[-1]], "n", len(pts))
        print("   joints", [(n, [round(x, 3) for x in ML @ p]) for n, p, _s in r["joints"]])
        print("   radii first/last", [round(x, 3) for x in r["radii"][:3]], [round(x, 3) for x in r["radii"][-3:]])
print("D1 objects", [(o.name, o.type, o.hide_viewport) for o in bpy.data.objects])
