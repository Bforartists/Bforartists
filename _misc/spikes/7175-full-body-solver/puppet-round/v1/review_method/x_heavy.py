"""Review X6: cost of one rig update (dependency graph) with a heavy mesh, headless.
  stack   : Subdivision placed before the Armature modifier (what the window run used: subdivision + armature on the CPU every update)
  dense   : the subdivided mesh made into plain mesh data in memory (weights kept), only the Armature modifier: a production-like dense mesh
The file's own Subdivision modifier (after the Armature, drawn on the GPU in the window) is switched off for both, and its levels reported.
args: <out json>"""
import os, sys, time, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import bpy
import rv
from rv import pp
OUT = sys.argv[sys.argv.index("--") + 1:][0]
R = pp.Rig(rv.MAP, os.path.join(HERE, "tmp")); S = R.S
mesh = bpy.data.objects[R.map["meshes"][0]]
res = dict(existing_modifiers=[(m.name, m.type, getattr(m, "levels", None), getattr(m, "render_levels", None), m.show_viewport) for m in mesh.modifiers])
print("modifiers", res["existing_modifiers"], flush=True)
for m in mesh.modifiers:
    if m.type == 'SUBSURF': m.show_viewport = False
solver = R.make_solver()
sc = pp.scenario(R, "reach", 1.0); pose, pins, _, plist = pp.solve_drag(R, solver, sc, collect=True)
items = R.plan("fk")

def per_update(label):
    R.reset_pose("fk"); corr = {}; t = []
    for p_ in plist:
        w, u = R.step(p_, items, corr); t.append(u * 1e3)
    dg = bpy.context.evaluated_depsgraph_get(); nv = len(mesh.evaluated_get(dg).data.vertices)
    r = dict(verts=nv, update_ms_median=float(np.median(t)), update_ms_p95=float(np.percentile(t, 95)))
    print("HEAVY %-14s verts %7d | one update per move: median %.1f ms p95 %.1f ms" % (label, nv, r["update_ms_median"], r["update_ms_p95"]), flush=True)
    return r

res["light"] = per_update("light")
arm = [m for m in mesh.modifiers if m.type == 'ARMATURE'][0]
for lv in (4, 5):
    m = mesh.modifiers.new("REVIEW_subsurf", 'SUBSURF'); m.levels = lv; m.render_levels = lv
    mesh.modifiers.move(len(mesh.modifiers) - 1, 0)
    res["stack_%d" % lv] = per_update("stack L%d" % lv)
    # dense: bake the subdivision into mesh data (armature off while baking), then armature only
    arm.show_viewport = False; R.reset_pose("fk")
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    new = bpy.data.meshes.new_from_object(mesh.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    old = mesh.data; mesh.modifiers.remove(m); mesh.data = new; arm.show_viewport = True
    res["dense_%d" % lv] = per_update("dense L%d" % lv)
    mesh.data = old; bpy.data.meshes.remove(new)
rv.dump(OUT, res)
