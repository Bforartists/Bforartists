"""T1: the tube finder on a body with reference joints. Per view (ortho and perspective): exact aim at the shoulder pixel and
10 jittered drops (random point on a 1 cm disc at the character); errors of the three joints against the reference joints
(Rigify deform bones, object-local space), distance of the medial line from the reference bone axis, root end, casts, ms.
  -- <subject: light|heavy|body_female_stylized|body_male_stylized> [aim: shoulder|mid]
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import placement, tube
import view_extra
from headless_views import MatView, VIEWS

subject = args()[0]
aim = args()[1] if len(args()) > 1 else "shoulder"
refs = json.load(open(os.path.join(ROOT, "blend", "ref_%s.json" % subject)))
body = {"light": "BIPED Light", "heavy": "BIPED Heavy"}.get(subject) or "GEO-" + subject
body = bpy.data.objects[body]
M = body.matrix_world
dg = bpy.context.evaluated_depsgraph_get()
# the rig copy and the mesh file must hold the same vertices (the references are valid in the mesh object's space)
co = [0.0] * (3 * len(body.data.vertices)); body.data.vertices.foreach_get("co", co)
rv = refs["mesh_verts"]
vdiff = max(abs(co[i * 3 + k] - rv[i][k]) for i in range(len(rv)) for k in range(3)) * 1000 if len(rv) * 3 == len(co) else None
J = {k: M @ Vector(refs["L"][k]) for k in ("shoulder", "elbow", "wrist", "hand_tip")}
REFPOLY = [J["shoulder"], J["elbow"], J["wrist"], J["wrist"] + (J["hand_tip"] - J["wrist"]).normalized() * 0.4]     # past the wrist: the hand axis (fingers run beyond the bone tail)
focus = M @ Vector((0, 0, 0.9))
rng = random.Random(7178)
VNAMES = ["front", "back", "low_front_up", "top", "three_q_fl", "three_q_fr", "deg60_arm", "left_side"]
res = dict(subject=subject, aim=aim, vertex_diff_mm_vs_rig_copy=vdiff, views={},
           method="tube.find_tube from the cursor ray; error = distance of the planned joint to the reference joint, mm, in the mesh object's space")


def aim_point():
    if aim == "shoulder":
        return J["shoulder"]
    return (J["elbow"] + J["wrist"]) / 2        # forearm


def evaluate(r):
    row = dict(ok=r["ok"], reason=r["reason"], casts=r["casts"] + r.get("seed_casts", 0), ms=r["ms"])
    if r["ok"]:
        j = {n: p for n, p, _s in r["joints"]}
        for k, ref in (("shoulder", "shoulder"), ("elbow", "elbow"), ("wrist", "wrist")):
            names = list(j)
            p = j[names[0]] if k == "shoulder" else (j[names[1]] if k == "elbow" else j[names[-2]])
            row[k] = (p - J[ref]).length * 1000
        row["tip"] = (j[list(j)[-1]] - J["hand_tip"]).length * 1000
        pts = r["points"]
        d = [poly_dist(p, REFPOLY) * 1000 for p in pts]
        row["medial_mean"], row["medial_max"] = sum(d) / len(d), max(d)
        root = r["joints"][0][1]
        row["root_ok"] = (root - J["shoulder"]).length < (root - J["wrist"]).length
        row["length_mm"] = r["length"] * 1000
        row["bends"] = [round(b["angle_deg"], 1) for b in r["bends"]]
    return row


for persp in (False, True):
    for vname in VNAMES:
        view = MatView(vname, focus, persp)
        key = "%s_%s" % (vname, "persp" if persp else "ortho")
        xy0 = view.project(aim_point())
        rows = []
        for i in range(11):
            if i == 0:
                xy = xy0
            else:
                ang, rad = rng.uniform(0, 2 * math.pi), 0.01 * math.sqrt(rng.random())
                u = view.world_per_unit(aim_point())
                xy = (xy0[0] + math.cos(ang) * rad / u, xy0[1] + math.sin(ang) * rad / u)
            o, d = view.ray_at(xy)
            r = tube.find_tube(dg, o, d, target=None, part="arm")
            rows.append(evaluate(r))
        res["views"][key] = dict(exact=rows[0], drops=rows[1:])
        # summary of the 10 jittered drops
        ok = [r for r in rows[1:] if r["ok"]]
        sm = dict(found=len(ok), of=10, exact_ok=rows[0]["ok"])
        for k in ("shoulder", "elbow", "wrist", "medial_mean", "medial_max", "casts", "ms"):
            xs = [r[k] for r in ok if k in r] if k not in ("casts", "ms") else [r[k] for r in rows[1:]]
            sm[k] = stats(xs)
        sm["root_ok"] = sum(1 for r in ok if r.get("root_ok"))
        if rows[0]["ok"]:
            sm["exact"] = {k: rows[0][k] for k in ("shoulder", "elbow", "wrist", "medial_mean")}
        sm["reasons"] = sorted(set(r["reason"] for r in rows if not r["ok"]))
        res["views"][key]["summary"] = sm
write_json("t1_%s_%s.json" % (subject, aim), res)
print("T1 %s aim=%s vertex_diff_mm=%s" % (subject, aim, vdiff))
for k, v in res["views"].items():
    s = v["summary"]
    f = lambda n: ("%.0f/%.0f" % (s[n]["median"], s[n]["max"])) if s[n].get("n") else "-"
    ex = ("ex %.0f/%.0f/%.0f" % (s["exact"]["shoulder"], s["exact"]["elbow"], s["exact"]["wrist"])) if "exact" in s else "ex -"
    print("  %-20s found %2d/10 root_ok %2d  sh %-9s el %-9s wr %-9s med %-9s casts %s ms %s  %s %s" % (
        k, s["found"], s["root_ok"], f("shoulder"), f("elbow"), f("wrist"), f("medial_mean"),
        int(s["casts"]["median"]), "%.1f" % s["ms"]["median"], ex, s["reasons"][:1]))
