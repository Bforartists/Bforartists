"""R2: the two arm sculpts (no reference joints). Own drop points: random points INSIDE the mesh (rejection sampling),
dropped from 13 views at 5 m perspective, with the operator's sculpt setting (orient longest_axis, no target).
Both meshes stay visible, as in the launcher's sculpt window. Inside test of every marker by closest-point sign and ray parity.
Also: closed or open mesh, first-call and later timing.
args: <which: lo|hi> <out json>"""
import os, sys, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *
sys.path.insert(0, CODE)
import placement
import bfa_rig_drop as rd
import bmesh

which, out_path = argv()[0], argv()[1]
names = {"lo": "Mirrored skin modifier mesh__0.001", "hi": "Mirrored skin modifier mesh.001__0.001"}
obj = bpy.data.objects[names[which]]
other = bpy.data.objects[names["hi" if which == "lo" else "lo"]]
R = dict(subject=which, object=obj.name)
dg = bpy.context.evaluated_depsgraph_get()

# first call in this process (the ray-cast tree is built on first use)
with bpy.data.libraries.load(os.path.join(WORK, "assets", "rig_parts.blend"), link=False) as (src, dst):
    dst.objects = ["Part Arm"]
defn = rd.definition_from_object(dst.objects[0]); tpl = rd.template_from(defn)
bpy.data.objects.remove(dst.objects[0])
ev = obj.evaluated_get(dg)
centre = obj.matrix_world @ (sum((Vector(c) for c in ev.bound_box), Vector()) / 8)
view = PixView(centre, (0, 0, 1), (0, 1, 0), persp=True)        # top view of both arms
xy = view.project(centre)
t0 = time.perf_counter(); r0 = placement.place_part(dg, view, xy, tpl, orient="longest_axis"); t_first = (time.perf_counter() - t0) * 1000
R["time_first_call_ms"] = t_first
R["first_call_object"] = r0["object"].name if r0["object"] else None

# mesh facts
bm = bmesh.new(); bm.from_mesh(ev.data)
R["verts"] = len(bm.verts)
R["non_manifold_edges"] = sum(1 for e in bm.edges if not e.is_manifold)
R["boundary_edges"] = sum(1 for e in bm.edges if e.is_boundary)
bm.free()
corners = [obj.matrix_world @ Vector(c) for c in ev.bound_box]
lo = Vector([min(c[i] for c in corners) for i in range(3)]); hi = Vector([max(c[i] for c in corners) for i in range(3)])
R["bbox_world"] = [lo, hi]
ax, ln, _c = placement.longest_axis(dg, obj)
R["long_axis"] = dict(dir=ax, length_m=ln)

# drop points: random points inside the mesh where both inside tests agree
rng = random.Random(9917)
pts, tries, disagree = [], 0, 0
while len(pts) < 30 and tries < 20000:
    tries += 1
    p = Vector([rng.uniform(lo[i], hi[i]) for i in range(3)])
    a, b = is_inside(ev, p)
    if a != b:
        disagree += 1
    if a and b:
        pts.append(p)
R["sample"] = dict(points=len(pts), tries=tries, inside_tests_disagree=disagree)

rows = []
times = []
for vname, (cd, up) in view_set().items():
    view = PixView(centre, cd, up, persp=True)
    for p in pts:
        xy = view.project(p)
        t0 = time.perf_counter()
        r = placement.place_part(dg, view, xy, tpl, orient="longest_axis")
        times.append((time.perf_counter() - t0) * 1000)
        row = dict(view=vname, state=r["state"], object=r["object"].name if r["object"] else None)
        if r["object"] is not None:
            row["inside_closest"] = {k: is_inside(ev, m["pos"])[0] for k, m in r["markers"].items()}
            row["inside_parity"] = {k: is_inside(ev, m["pos"])[1] for k, m in r["markers"].items()}
            row["confident"] = {k: m["confident"] for k, m in r["markers"].items()}
        rows.append(row)
R["rows"] = rows
mk = [(k, r["inside_closest"][k], r["inside_parity"][k], r["confident"][k]) for r in rows if "inside_closest" in r and r["object"] == obj.name for k in r["inside_closest"]]
R["summary"] = dict(
    drops=len(rows), states={s: sum(1 for r in rows if r["state"] == s) for s in ("ok", "doubtful", "miss")},
    chosen_other_object=sum(1 for r in rows if r["object"] == other.name),
    markers=len(mk), inside_closest=sum(1 for m in mk if m[1]), inside_parity=sum(1 for m in mk if m[2]),
    confident=sum(1 for m in mk if m[3]), confident_inside=sum(1 for m in mk if m[3] and m[1]),
    by_marker={k: [sum(1 for m in mk if m[0] == k and m[1]), sum(1 for m in mk if m[0] == k)] for k in ("shoulder", "elbow", "wrist")},
    ms_median=stats(times)["median"], ms_max=stats(times)["max"])
dump(out_path, R)
print("R2", which, R["verts"], "non-manifold", R["non_manifold_edges"], "boundary", R["boundary_edges"], "first ms %.2f" % t_first, R["sample"], json.dumps(R["summary"]))
