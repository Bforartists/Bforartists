"""T2: place_part on the biped for every view, exact and jittered drops; error per marker against the reference joints."""
import sys, os, random, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import placement
from headless_views import MatView, VIEWS

subject = args()[0]
refs = load_refs(subject)
dg = bpy.context.evaluated_depsgraph_get()
body = bpy.data.objects["BIPED Light" if subject == "light" else "BIPED Heavy"]
M = body.matrix_world
J = {k: M @ Vector(refs["L"][k]) for k in ("shoulder", "elbow", "wrist")}
template = dict(root="shoulder", max_thickness=0.35, markers={k: J[k] - J["shoulder"] for k in ("shoulder", "elbow", "wrist")})
AXIS = {"shoulder": ("shoulder", "elbow"), "elbow": ("shoulder", "elbow"), "wrist": ("elbow", "wrist")}
focus = M @ Vector((0, 0, 0.9))
rng = random.Random(7178)
res = dict(subject=subject, method="drop at the shoulder pixel; elbow and wrist from the template offsets; error against the reference joints, mm",
           clothes_rule="body = object with most evaluated vertices among those the ray crosses; no target given", views={})


def errs(markers):
    out = {}
    for k in J:
        p = markers[k]["pos"]
        a, b = (J[AXIS[k][0]], J[AXIS[k][1]])
        al, ac = axis_split(p, a, b)
        al_ref, _ = axis_split(J[k], a, b)
        out[k] = dict(total=(p - J[k]).length * 1000, along=(al - al_ref) * 1000, across=ac * 1000, confident=markers[k]["confident"])
    return out


for persp in (False, True):
    for vname in VIEWS:
        view = MatView(vname, focus, persp)
        key = "%s_%s" % (vname, "persp" if persp else "ortho")
        # method floor: exact ray through each reference joint
        floor = {}
        for k in J:
            xy = view.project(J[k]); o, d = view.ray_at(xy)
            c, en, ex, th, obj, conf = placement.thickness_centre(dg, o, d, 20.0)
            if c is None:
                floor[k] = dict(hit=False); continue
            a, b = J[AXIS[k][0]], J[AXIS[k][1]]
            al, ac = axis_split(c, a, b); al_r, _ = axis_split(J[k], a, b)
            floor[k] = dict(hit=True, total=(c - J[k]).length * 1000, along=(al - al_r) * 1000, across=ac * 1000, thickness_mm=th * 1000, confident=conf)
        xy0 = view.project(J["shoulder"])
        exact = placement.place_part(dg, view, xy0, template, frame=M.to_3x3())
        row = dict(floor=floor, state_exact=exact["state"])
        if exact["markers"]:
            row["exact"] = errs(exact["markers"])
        jit = {k: [] for k in J}; jit_al = {k: [] for k in J}; jit_ac = {k: [] for k in J}
        states = []
        for i in range(10):
            ang, rad = rng.uniform(0, 2 * math.pi), 0.01 * math.sqrt(rng.random())      # up to 1 cm at the character, uniform on a disc
            u = view.world_per_unit(J["shoulder"])
            xy = (xy0[0] + math.cos(ang) * rad / u, xy0[1] + math.sin(ang) * rad / u)
            r = placement.place_part(dg, view, xy, template, frame=M.to_3x3())
            states.append(r["state"])
            if not r["markers"]:
                continue
            e = errs(r["markers"])
            for k in J:
                jit[k].append(e[k]["total"]); jit_al[k].append(e[k]["along"]); jit_ac[k].append(e[k]["across"])
        row["jitter_states"] = {s: states.count(s) for s in set(states)}
        row["jitter"] = {k: dict(total=stats(jit[k]), along_abs_median=statistics.median([abs(x) for x in jit_al[k]]) if jit_al[k] else None,
                                 across=stats(jit_ac[k])) for k in J}
        res["views"][key] = row
# summary table: median of per-drop errors, max, by view and marker
summ = {}
for vk, row in res["views"].items():
    summ[vk] = {k: dict(jitter_median_mm=row["jitter"][k]["total"].get("median"), jitter_max_mm=row["jitter"][k]["total"].get("max"),
                        exact_mm=row.get("exact", {}).get(k, {}).get("total"), floor_mm=row["floor"][k].get("total")) for k in J}
res["summary"] = summ
write_json("placement_%s.json" % subject, res)
print("T2 %s table (median/max jittered mm; exact; floor) per view:" % subject)
for vk, s in summ.items():
    print("  %-22s" % vk, " ".join("%s %s/%s ex %s fl %s" % (k[:3], *(("%.1f" % x) if x is not None else "-" for x in (s[k]["jitter_median_mm"], s[k]["jitter_max_mm"], s[k]["exact_mm"], s[k]["floor_mm"]))) for k in J), res["views"][vk]["jitter_states"])
