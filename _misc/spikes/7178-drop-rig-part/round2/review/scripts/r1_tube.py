"""R1: the tube finder (tube.find_tube, read-only import) with the review's own camera, views, aims and jitter, on BOTH arms.
  -- <subject biped_light|biped_heavy|body_female_stylized|body_male_stylized> [float]
float: the body is cut at |x| < 0.17 m (mesh local) so the arms float with an open end at the shoulder (root rule: the thicker end)."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *
import tube

A = args()
subject = A[0]
floating = len(A) > 1 and A[1] == "float"
NAMES = {"biped_light": "BIPED Light", "biped_heavy": "BIPED Heavy", "body_female_stylized": "GEO-body_female_stylized", "body_male_stylized": "GEO-body_male_stylized"}
body = bpy.data.objects[NAMES[subject]]
refs = json.load(open(os.path.join(RV, "tmp", "refs_%s.json" % subject)))
co = [0.0] * (3 * len(body.data.vertices)); body.data.vertices.foreach_get("co", co)
rv = refs["verts"]
vdiff = max(abs(co[i * 3 + k] - rv[i][k]) for i in range(len(rv)) for k in range(3)) * 1000 if len(rv) * 3 == len(co) else "vertex count differs"
M = body.matrix_world
if floating:
    import bmesh
    bm = bmesh.new(); bm.from_mesh(body.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if abs(v.co.x) < 0.17], context='VERTS')
    bm.to_mesh(body.data); bm.free()
    for o in bpy.data.objects:            # other meshes (clothes, eyes) out of the way
        if o.type == 'MESH' and o is not body:
            o.hide_viewport = True
    bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
J = {s: {k: (M @ Vector(v) if v else None) for k, v in refs[s].items()} for s in "LR"}
for s in "LR":
    J[s]["tipref"] = J[s].get("finger_tip") or J[s]["hand_bone_tail"]
target = M @ Vector((0, 0, 0.9 if "biped" in subject else 0.85))
VIEWS = [("front", 0, 0), ("back", 180, 0), ("high_front", 0, 30), ("low_front", 0, -20), ("turn15", 15, 0), ("turn30", 30, 0),
         ("turn60", 60, 0), ("back34_arm", 135, 0), ("top", 0, 89.9), ("side_arm", 90, 0), ("side_far", -90, 0), ("far34", -45, 10)]
MODES = [("ortho", 5.0), ("persp5", 5.0), ("persp2.5", 2.5)]
AIMS = ["shoulder", "upper_mid", "elbow", "forearm_mid", "wrist"]
rng = random.Random(20261210)


def aim_point(j, a):
    return {"shoulder": j["shoulder"], "upper_mid": (j["shoulder"] + j["elbow"]) / 2, "elbow": j["elbow"],
            "forearm_mid": (j["elbow"] + j["wrist"]) / 2, "wrist": j["wrist"]}[a]


rows = []
for side in "LR":
    j = J[side]
    poly = [j["shoulder"], j["elbow"], j["wrist"], j["tipref"]]
    sg = 1 if side == "L" else -1
    for vname, az, el in VIEWS:
        for mname, dist in MODES:
            cam = PixCam(target, sg * az, el, "ortho" if mname == "ortho" else "persp", dist)
            for aim in AIMS:
                p = aim_point(j, aim)
                for k in range(9):
                    px = cam.px_of(p) if k == 0 else jitter_px(cam, p, rng)
                    o, d = cam.ray_px(*px)
                    r = tube.find_tube(dg, o, d, target=None, part="arm")
                    row = dict(side=side, view=vname, mode=mname, aim=aim, k=k, ok=r["ok"], reason=r["reason"], ms=r["ms"], casts=r["casts"],
                               snapped_cm=r.get("snapped_cm"))
                    if r["ok"]:
                        jn = [q for _n, q, _s in r["joints"]]
                        row["e_sh"] = (jn[0] - j["shoulder"]).length * 1000
                        row["e_el"] = (jn[1] - j["elbow"]).length * 1000
                        row["e_wr"] = (jn[-2] - j["wrist"]).length * 1000
                        dl = [poly_dist(q, poly) * 1000 for q in r["points"]]
                        row["line_med"] = statistics.median(dl)
                        row["right_limb"] = row["line_med"] < 40.0
                        row["root_ok"] = (jn[0] - j["shoulder"]).length < (jn[0] - j["tipref"]).length
                        row["root_end"] = r["root_end"]
                        row["bends"] = len(r["bends"])
                    rows.append(row)
res = dict(subject=subject, floating=floating, vertex_diff_mm=vdiff, n=len(rows), rows=rows)
write_json("r1_tube_%s%s.json" % (subject, "_float" if floating else ""), res)
ok = [r for r in rows if r["ok"]]
print("R1 %s float=%s vdiff=%s drops %d found %d right-limb %d root_ok(right limb) %d ms median %.1f max %.1f over20 %d" % (
    subject, floating, vdiff, len(rows), len(ok), sum(r["right_limb"] for r in ok), sum(1 for r in ok if r["right_limb"] and r["root_ok"]),
    med([r["ms"] for r in rows]), max(r["ms"] for r in rows), sum(1 for r in rows if r["ms"] > 20)))
