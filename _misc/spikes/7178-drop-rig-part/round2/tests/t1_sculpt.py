"""T1 on the sculpted arm meshes (no reference joints): root end, joint positions, bends, inside rate, ms per search.
Drops on the centroid of a slice along the long axis (t = 0.15, 0.3, 0.5), 8 views, orthographic and perspective, the other mesh hidden.
  -- <sculpt|sculpt_hi>"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import placement, tube, view_extra
from headless_views import MatView
subject = args()[0]
nm = {"sculpt": "Mirrored skin modifier mesh__0.001", "sculpt_hi": "Mirrored skin modifier mesh.001__0.001"}[subject]
body = bpy.data.objects[nm]
for o in bpy.data.objects:
    if o.type == 'MESH' and o is not body:
        o.hide_viewport = True
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
ax, length, corners = placement.longest_axis(dg, body)
M = body.matrix_world
mn = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
co = [0.0] * (3 * len(body.data.vertices)); body.data.vertices.foreach_get("co", co)
W = [M @ Vector(co[i:i + 3]) for i in range(0, len(co), 3)]
ac = [(w - mn).dot(ax) for w in W]; a0 = min(ac)
centre = (mn + Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))) / 2


def inside(p):
    return all(len([h for h in placement.all_hits(dg, p, Vector((sg, 0, 0)), 20.0) if h["obj"] == body]) % 2 == 1 for sg in (1, -1))


def slice_centre(t):
    pts = [w for w, a in zip(W, ac) if a0 + (t - 0.02) * length <= a <= a0 + (t + 0.02) * length]
    return sum(pts, Vector()) / len(pts)


rows = []
t_first = None
for persp in (False, True):
    for vn in ("front", "back", "low_front_up", "top", "three_q_fl", "three_q_fr", "deg60_arm", "left_side"):
        view = MatView(vn, centre, persp)
        for tt in (0.15, 0.3, 0.5):
            aim = slice_centre(tt)
            xy = view.project(aim)
            if xy is None:
                continue
            o, d = view.ray_at(xy)
            r = tube.find_tube(dg, o, d, part="arm", common=dict(max_radius=0.2))
            row = dict(view=vn, persp=persp, t=tt, ok=r["ok"], reason=r["reason"], ms=r["ms"], casts=r["casts"] + r.get("seed_casts", 0), snapped=r.get("snapped_cm"))
            if r["ok"]:
                row["root"] = list(r["points"][0]); row["tip"] = list(r["points"][-1]); row["root_end"] = r["root_end"]; row["length"] = r["length"]
                row["bends"] = [b["angle_deg"] for b in r["bends"]]
                ins = [inside(p) for p in r["points"]]; row["points_inside"] = [sum(ins), len(ins)]
                row["joints_inside"] = [inside(p) for _n, p, _s in r["joints"]]
            rows.append(row)
ok = [r for r in rows if r["ok"]]
# root consistency: cluster the roots (10 cm) and take the largest cluster
cl = []
for r in ok:
    p = Vector(r["root"])
    for c in cl:
        if (c["c"] - p).length < 0.15:
            c["n"] += 1; break
    else:
        cl.append(dict(c=p, n=1))
cl.sort(key=lambda c: -c["n"])
res = dict(subject=subject, vertices=len(body.data.vertices), drops=len(rows), found=len(ok),
           missed=[r["reason"] for r in rows if not r["ok"]][:5],
           root_clusters=[dict(n=c["n"], at=[round(x, 3) for x in c["c"]]) for c in cl[:4]],
           root_in_main_cluster=cl[0]["n"] if cl else 0,
           root_end_kinds={k: sum(1 for r in ok if r["root_end"] == k) for k in set(r["root_end"] for r in ok)},
           points_inside=[sum(r["points_inside"][0] for r in ok), sum(r["points_inside"][1] for r in ok)],
           joints_inside=[sum(sum(r["joints_inside"]) for r in ok), sum(len(r["joints_inside"]) for r in ok)],
           with_bend=sum(1 for r in ok if r["bends"]), ms=stats([r["ms"] for r in rows]), casts=stats([r["casts"] for r in rows]),
           ms_over_20=sum(1 for r in rows if r["ms"] > 20), rows=rows)
write_json("t1_%s.json" % subject, res)
print("T1 %s drops %d found %d, root in main cluster %d (clusters %s), points inside %s, joints inside %s, bends %d, ms median %.1f max %.1f over20 %d, casts median %d" % (
    subject, len(rows), len(ok), res["root_in_main_cluster"], [c["n"] for c in cl[:4]], res["points_inside"], res["joints_inside"], res["with_bend"], res["ms"]["median"], res["ms"]["max"], res["ms_over_20"], res["casts"]["median"]))
