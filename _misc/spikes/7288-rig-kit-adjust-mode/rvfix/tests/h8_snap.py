# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H8: the depth error of "snap to the middle" (adjust.snap_to_middle's rule: the first object hit, the middle of its first two hits; one hit: 5 mm inside).
Reference: the middle of the whole limb along the same ray (first entry and last exit across every target object). Front view rays (along +Y) through the guessed joints
and the midpoints between them. Robot (28 pieces: across pieces), skeleton (thin bones, open mesh), light biped arm (thick, one closed mesh)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
res = {}


LIMB_LENGTH = dict(robot=1.0, skeleton=3.5, light_arm=0.7)


def measure(label, names, pts):
    dg = bpy.context.evaluated_depsgraph_get()
    rows = []
    for nm, p in pts:
        o = Vector(p) - Vector((0, 50, 0)); d = Vector((0, 1, 0))
        hits = [h for h in placement.all_hits(dg, o, d, 1e4) if h["obj"] is not None and h["obj"].name in names]
        if not hits:
            rows.append(dict(at=nm, hits=0)); continue
        first = hits[0]
        snap = A.middle_of_hits(hits, max(0.24, 0.5 * LIMB_LENGTH[label]))          # the fixed rule: first entry to last exit across the targets within the limit
        whole = (hits[0]["location"] + hits[-1]["location"]) / 2
        rows.append(dict(at=nm, hits=len(hits), objects=len(set(h["obj"].name for h in hits)), first_object=first["obj"].name, limb_depth_mm=round((hits[-1]["location"] - hits[0]["location"]).length * 1000),
                         snap_depth_error_mm=round(abs((snap - whole).dot(d)) * 1000, 1)))
    res[label] = rows
    errs = [r["snap_depth_error_mm"] for r in rows if r.get("hits")]
    print("SNAP", label, "max", max(errs) if errs else None, json.dumps(rows)[:1500])


bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "Arms-v2.blend"))
register_all()
d = defn()
J = {"shoulder": (-4.447, -1.067, 0.55), "elbow": (-4.973, -1.013, 0.148), "wrist": (-5.141, -1.229, -0.002), "hand_tip": (-5.425, -1.695, -0.364)}
seq = ["shoulder", "elbow", "wrist", "hand_tip"]
pts = []
for a, b in zip(seq, seq[1:]):
    pts += [(a, J[a]), (a + "-" + b, tuple((Vector(J[a]) + Vector(J[b])) / 2))]
names = set(o.name for o in bpy.data.collections["NoRig-Arm-RobotParts"].objects if o.type == 'MESH')
measure("robot", names, pts)
JS = {"shoulder": (-7.766, 0.294, 1.144), "elbow": (-7.28, 0.516, 0.485), "wrist": (-6.965, 0.759, -0.902), "hand_tip": (-6.698, 0.922, -1.769)}
pts = []
for a, b in zip(seq, seq[1:]):
    for f in (0.25, 0.5, 0.75):
        pts.append(("%s-%s %.2f" % (a, b, f), tuple(Vector(JS[a]).lerp(Vector(JS[b]), f))))
measure("skeleton", {"Object_4"}, pts)
bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "mesh__biped_light.blend"))
body = bpy.data.objects["BIPED Light"]
REF = json.load(open(os.path.join(BLEND, "ref_light.json")))
JL = {k: body.matrix_world @ Vector(v) for k, v in REF["L"].items() if v}
pts = [("%s-%s %.2f" % (a, b, f), tuple(JL[a].lerp(JL[b], f))) for a, b in (("shoulder", "elbow"), ("elbow", "wrist")) for f in (0.25, 0.5, 0.75)]
measure("light_arm", {"BIPED Light"}, pts)
write("h8_snap", res)
