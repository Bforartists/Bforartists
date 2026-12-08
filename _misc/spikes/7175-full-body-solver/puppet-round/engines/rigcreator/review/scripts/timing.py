"""Cost of one dependency update (the 'map update' of a drag step) on a rig, single process. Generic: map path as argument.
Conditions: as loaded (meshes with their modifiers); mesh modifiers off (viewport); mesh objects hidden from the view layer (armature only).
Each: 3 warm-up + 60 updates, each after writing every control of the FK plan (a small turn), the way a drag step writes. Median and p90 in ms.
usage: ... --python timing.py -- <map.json> <tag>"""
import sys, os, json, time, math
RV = "<work>/engines/rigcreator/review"
for p in (RV + "/frozen/solver", RV + "/frozen"):
    if p not in sys.path: sys.path.insert(0, p)
import bpy
import numpy as np
from mathutils import Quaternion
import puppet as pp

A = sys.argv[sys.argv.index("--") + 1:]
R = pp.Rig(A[0], RV + "/tmp"); tag = A[1]
items = R.plan("fk"); ctl = [it[0] for it in items]
ob = R.ob
info = dict(file=os.path.basename(bpy.data.filepath), bones=len(ob.data.bones), deform=sum(1 for b in ob.data.bones if b.use_deform),
            constraints=sum(len(p.constraints) for p in ob.pose.bones), drivers=len(ob.animation_data.drivers) if ob.animation_data else 0,
            addon_group=hasattr(type(ob), "RGC_Armature_GrupsProps"), controls_written=len(ctl),
            meshes={m: dict(verts=len(bpy.data.objects[m].data.vertices), modifiers=[(md.type, md.show_viewport) for md in bpy.data.objects[m].modifiers]) for m in R.map["meshes"]})


def run(label, n=60):
    ts = []
    for k in range(n + 3):
        a = 0.002 * (1 if k % 2 else -1)
        for c in ctl:
            p = ob.pose.bones[c]
            if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = p.rotation_quaternion @ Quaternion((1, 0, 0), a)
            else: p.rotation_euler.x += a
        t0 = time.perf_counter(); R.vl.update(); dt = (time.perf_counter() - t0) * 1e3
        if k >= 3: ts.append(dt)
    r = dict(median_ms=float(np.median(ts)), p90_ms=float(np.percentile(ts, 90)), min_ms=float(min(ts)))
    print("TIMING %-40s median %.2f ms p90 %.2f min %.2f" % (label, r["median_ms"], r["p90_ms"], r["min_ms"]), flush=True)
    return r


out = dict(info=info)
out["as_loaded"] = run("as loaded")
saved = {}
for m in R.map["meshes"]:
    for md in bpy.data.objects[m].modifiers:
        saved[(m, md.name)] = md.show_viewport
        if md.type != "ARMATURE": md.show_viewport = False
out["mesh_without_other_modifiers"] = run("mesh: armature modifier only")
for m in R.map["meshes"]:
    for md in bpy.data.objects[m].modifiers: md.show_viewport = False
out["mesh_modifiers_all_off"] = run("mesh: all modifiers off")
for m in R.map["meshes"]:
    bpy.data.objects[m].hide_viewport = True
out["armature_only"] = run("armature only (mesh hidden)")
print("INFO", json.dumps(info), flush=True)
pp.dumpj(RV + "/out/timing_%s.json" % tag, out)
