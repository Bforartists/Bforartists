# SPDX-License-Identifier: GPL-2.0-or-later
"""G1 (headless): the guesses of guess.py on the v2 arm file: robot arm (object tree), alien arm (group), skeleton arm (shape), and the default shape.
Prints and writes results/g1_guess.json."""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import guess, limb, tube
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "arms_test.blend"))
dg = bpy.context.evaluated_depsgraph_get()
res = {}


def rd(g):
    if g is None:
        return None
    return dict(kind=g["kind"], text=g["text"], confidence=g["confidence"], joints={n: [round(c, 3) for c in p] for n, p, _s in g["joints"]}, length=round(g["length"], 3),
                targets=len(g["targets"]), notes=g["notes"], hinted=g.get("hinted"))


def cen(o):
    lo, hi = guess._bbox(o)
    return (lo + hi) / 2


# robot
obj = bpy.data.objects["Plate_Prosthetic_Mat_0"]
t0 = time.perf_counter()
print("tree_applicable", guess.tree_applicable(obj))
g = guess.tree_guess(obj, "arm")
res["robot_ms"] = round((time.perf_counter() - t0) * 1000, 1)
res["robot"] = rd(g)
J = {n: p for n, p, _s in g["joints"]}
ref = dict(shoulder=cen(bpy.data.objects["Shoulder_Joint_Prosthetic_Mat_0"]), elbow=cen(bpy.data.objects["Elbow_Joint_Prosthetic_Mat_0"]))
ref["wrist"] = (cen(bpy.data.objects["Wrist_Prosthetic_Mat_0"]) + cen(bpy.data.objects["Wrist_Bracers_Prosthetic_Mat_0"])) / 2
res["robot_dist_to_joint_piece_m"] = {k: round((J[k] - v).length, 4) for k, v in ref.items()}
res["robot_pivots"] = sorted(set(tuple(round(c, 3) for c in bpy.data.objects[n].matrix_world.translation) for n in ("Shoulder_Joint", "Elbow_Joint", "Wrist")))
print(json.dumps(res["robot"], indent=1)[:1500])
print("dist", res["robot_dist_to_joint_piece_m"], "pivots", res["robot_pivots"])
# alien
alien = bpy.data.objects["Volume173_Volume172_0"]
grp = guess.group_of(alien)
print("alien group", [o.name for o in grp])
t0 = time.perf_counter()
P = guess.world_points(dg, grp)
lo, hi = P.min(axis=0), P.max(axis=0)
print("alien extent", [round(float(x), 3) for x in hi - lo])
hp = Vector(P[len(P) // 2])
g = guess.group_guess(dg, grp, "arm", hp)
res["alien_ms"] = round((time.perf_counter() - t0) * 1000, 1)
res["alien"] = rd(g)
res["alien_extent"] = [round(float(x), 3) for x in hi - lo]
print("alien", json.dumps(res["alien"])[:900])
g2 = guess.shape_guess(dg, grp, "arm", hp)
res["alien_shape"] = rd(g2)
print("alien shape", json.dumps(res["alien_shape"])[:700])
# skeleton
sk = bpy.data.objects["Object_4"]
t0 = time.perf_counter()
g = guess.shape_guess(dg, [sk], "arm")
res["bones_shape_ms"] = round((time.perf_counter() - t0) * 1000, 1)
res["bones_shape"] = rd(g)
print("bones shape", json.dumps(res["bones_shape"])[:900])
P = guess.world_points(dg, [sk]); res["bones_extent"] = [round(float(x), 3) for x in (P.max(axis=0) - P.min(axis=0))]
# simple and sculpt: tree not applicable
for n in ("Mirrored skin modifier mesh__0.008", "Mirrored skin modifier mesh.001__0.001"):
    res["tree_applicable_" + n[-5:]] = guess.tree_applicable(bpy.data.objects[n])
d = guess.default_guess("arm", Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 0, 1)), 0.7)
res["default"] = rd(d)
write_json("g1_guess.json", res)
