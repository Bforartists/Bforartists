"""T2 addition: the sculpt arm meshes (no rig, no reference joints). Inside test, thickness, template orientation, time per place_part."""
import sys, os, random, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import placement
from headless_views import MatView, VIEWS

subject = args()[0]            # sculpt (3k mesh) | sculpt_hi (198k mesh) | light (time reference only)
if subject == "light":
    body = bpy.data.objects["BIPED Light"]
else:
    names = {"sculpt": "Mirrored skin modifier mesh__0.001", "sculpt_hi": "Mirrored skin modifier mesh.001__0.001"}
    body = bpy.data.objects[names[subject]]
    for o in bpy.data.objects:
        if o.type == 'MESH' and o is not body:
            o.hide_viewport = True        # the two meshes overlap a little in X: only the subject is shot at
    bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
ax, length, corners = placement.longest_axis(dg, body)
mn = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
mx = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
centre = (mn + mx) / 2
res = dict(subject=subject, object=body.name, vertices=len(body.data.vertices), long_axis_world=[round(x, 4) for x in ax],
           long_axis_length_m=length, bbox_min=list(mn), bbox_max=list(mx),
           rule="template long axis (shoulder->wrist) turned along the longest bounding-box axis; elbow side = side with more bbox ahead of the drop point")
if subject == "light":
    template = dict(root="shoulder", max_thickness=0.35, markers={"shoulder": Vector(), "elbow": Vector((0.275, 0.012, -0.005)), "wrist": Vector((0.505, -0.003, -0.005))})
else:
    template = dict(root="shoulder", max_thickness=0.35, markers={"shoulder": Vector(), "elbow": Vector((0.275, 0.012, -0.005)), "wrist": Vector((0.505, -0.003, -0.005))})


def inside(p):
    """odd number of surface crossings in +X and in -X (hits on the subject only)"""
    for sgn in (1, -1):
        n = len([h for h in placement.all_hits(dg, p, Vector((sgn, 0, 0)), 20.0) if h["obj"] == body])
        if n % 2 == 0:
            return False
    return True


# slice centroids along the long axis: a point inside the limb at each fraction t
M = body.matrix_world
vs = body.data.vertices
co = [0.0] * (3 * len(vs)); vs.foreach_get("co", co)
W = [M @ Vector(co[i:i + 3]) for i in range(0, len(co), 3)]
ac = [(w - mn).dot(ax) for w in W]
a0 = min(ac)


def slice_centre(t):
    lo, hi = a0 + (t - 0.02) * length, a0 + (t + 0.02) * length
    pts = [w for w, a in zip(W, ac) if lo <= a <= hi]
    return sum(pts, Vector()) / len(pts)


rng = random.Random(7178)
rows, ths, times = [], [], []
first_time = None
first_time = None
for persp in (False, True):
    for vname in VIEWS:
        view = MatView(vname, centre, persp)
        for t in ((0.15, 0.3, 0.5) if subject != 'light' else ()):
            P = slice_centre(t)         # centroid of the slice of vertices at fraction t of the long axis
            xy0 = view.project(P)
            for i in range(5):
                xy = xy0 if i == 0 else (xy0[0] + rng.uniform(-0.01, 0.01), xy0[1] + rng.uniform(-0.01, 0.01))
                t0 = time.perf_counter()
                r = placement.place_part(dg, view, xy, template, orient=None if subject == "light" else "longest_axis")
                dt = (time.perf_counter() - t0) * 1000
                if first_time is None:
                    first_time = dt
                else:
                    times.append(dt)
                row = dict(view=("persp_" if persp else "ortho_") + vname, t=t, jitter=i > 0, state=r["state"])
                if r["markers"]:
                    row["inside"] = {k: inside(m["pos"]) for k, m in r["markers"].items()}
                    row["thickness_mm"] = {k: m["thickness"] * 1000 for k, m in r["markers"].items()}
                    row["confident"] = {k: m["confident"] for k, m in r["markers"].items()}
                    for k, m in r["markers"].items():
                        ths.append(m["thickness"] * 1000)
                rows.append(row)
# timing: 20 timed calls on a fixed front view, drop on the long axis centre
view = MatView("front", centre, False); xy0 = view.project(slice_centre(0.3) if subject != 'light' else M @ Vector((0.195, 0, 1.415)) )
tt = []
for i in range(21):
    t0 = time.perf_counter(); placement.place_part(dg, view, (xy0[0] + 0.001 * i, xy0[1]), template, orient=None if subject == "light" else "longest_axis"); tt.append((time.perf_counter() - t0) * 1000)
res["time_first_call_ms"] = tt[0]
res["time_first_call_in_process_ms"] = first_time
res["timing_state"] = placement.place_part(dg, view, xy0, template, orient=None if subject == "light" else "longest_axis")["state"]
res["time_median_ms_20_calls"] = statistics.median(tt[1:])
res["time_median_ms_sweep"] = (statistics.median(times) if times else None)
hit = [r for r in rows if "inside" in r]
missed_info = len(rows) - len(hit)
mk = [(k, v) for r in hit for k, v in r["inside"].items()]
res["drops"] = len(rows); res["drops_missed_mesh"] = len(rows) - len(hit)
res["drops_states"] = {s: sum(1 for r in rows if r["state"] == s) for s in ("ok", "doubtful", "miss")}
res["markers_checked"] = len(mk); res["markers_inside"] = sum(1 for _k, v in mk if v)
res["markers_inside_by_name"] = {k: [sum(1 for kk, v in mk if kk == k and v), sum(1 for kk, v in mk if kk == k)] for k in template["markers"]}
res["markers_inside_when_all_confident"] = [sum(1 for r in hit if all(r["confident"].values()) for v in r["inside"].values() if v), sum(1 for r in hit if all(r["confident"].values()) for v in r["inside"].values())]
res["thickness_mm"] = stats(ths)
res["rows"] = rows
write_json(("timing_%s.json" if subject == "light" else "placement_%s.json") % subject, res)
print("T2 %s: long axis %s (%.3f m), drops %d (miss %d, states %s), markers inside %d/%d, confident-only %s, thickness %s, ms/call median %.3f (timing drop state %s, first call in process %s ms)" % (
    subject, res["long_axis_world"], length, res["drops"], res["drops_missed_mesh"], res["drops_states"], res["markers_inside"], res["markers_checked"],
    res["markers_inside_when_all_confident"], {k: round(v, 1) for k, v in res["thickness_mm"].items()}, res["time_median_ms_20_calls"], res["timing_state"], res["time_first_call_in_process_ms"]))
