"""Review 3 copy (output path changed to review3/bodymech) of bodymech/cost.py, itself a COPY of review2/rv_cost.py (paths only changed). Original: what does the spike's 'rig update' timing measure?
 A: meshes visible (spike 'with meshes')     B: meshes hide_set(True) (spike 'armature only')
 C: meshes hide_viewport=True (object really out of the viewport depsgraph)   D: meshes visible, armature modifiers off
 E: no change at all, just view_layer.update()   F: all body controls changed (as in a solver step), meshes visible
Also: are drivers valid, simple expressions, and is a hidden (hide_set) mesh still deformed?
Run: bforartists.exe -b --factory-startup --python rv_cost.py -- <key> <blend path or ''>"""
import bpy, sys, os, json, time, math
import numpy as np
P2 = "C:/3D_Stuff/bfa_spikes/7175-full-body-solver/p2"; SP = os.path.dirname(P2)
sys.path.insert(0, P2); sys.path.insert(0, SP)
from rigio import open_rig, find_armature
a = sys.argv[sys.argv.index("--") + 1:]
key, src = a[0], (a[1] or None)
info = open_rig(key, src); rig = find_armature(); pb = rig.pose.bones; vl = bpy.context.view_layer
print("OPEN", key, info.get("opened_via") or info.get("fbx_operator"))
run = json.load(open(os.path.join(P2, "results", "run_%s.json" % key)))
fc = run["final"]["ctrl"]
for limb, s in run["switch_info"].items():
    if s.get("fk_value") is not None and "error" not in s: pb[s["bone"]][s["prop"]] = s["fk_value"]
rig.update_tag(); vl.update()
# drivers
nd = nbad = nscript = nsimple = 0
for owner in (rig, rig.data):
    ad = owner.animation_data
    if not ad: continue
    for fcu in ad.drivers:
        nd += 1; d = fcu.driver
        if not d.is_valid or not fcu.is_valid: nbad += 1; print("  invalid driver", fcu.data_path, [(v.name, [(t.id.name if t.id else None, t.data_path, t.bone_target) for t in v.targets]) for v in d.variables])
        if d.type == 'SCRIPTED':
            nscript += 1; nsimple += int(d.is_simple_expression)
print("DRIVERS", key, "total", nd, "invalid", nbad, "scripted", nscript, "of which simple expressions", nsimple, "autoexec", bpy.app.autoexec_fail is not None and bpy.context.preferences.filepaths.use_scripts_auto_execute)
meshes = [o for o in bpy.data.objects if o.type == 'MESH' and (any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers) or o.parent == rig)]
vis = [o for o in meshes if o.visible_get()]
dg = bpy.context.evaluated_depsgraph_get()
nv = sum(len(o.evaluated_get(dg).data.vertices) for o in vis)
mods = {o.name: [(m.type, m.show_viewport) for m in o.modifiers] for o in vis}
print("MESHES", key, "attached", len(meshes), "visible", len(vis), "verts(visible, evaluated)", nv)
for o in vis[:12]: print("   ", o.name, len(o.data.vertices), "->", len(o.evaluated_get(dg).data.vertices), mods[o.name][:5])
hand = fc.get("hand_L") or fc.get("hand_R")
body = [c for c in fc.values() if c]
def wiggle(names, k):
    ang = 0.02 * math.sin(k * 0.7)
    for n in names:
        p = pb[n]
        if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = (math.cos(ang / 2), math.sin(ang / 2), 0, 0)
        elif p.rotation_mode == 'AXIS_ANGLE': p.rotation_axis_angle = (ang, 1, 0, 0)
        else: p.rotation_euler = (ang, 0, 0)
def timeit(names, n=200, change=True):
    ts = []
    for k in range(n + 20):
        if change: wiggle(names, k)
        t = time.perf_counter(); vl.update(); dt = (time.perf_counter() - t) * 1e3
        if k >= 20: ts.append(dt)
    return round(float(np.median(ts)), 3)
def first_vert(o):
    return np.array(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices[0].co)
R = {}
R["A_visible_one_control"] = timeit([hand])
R["F_visible_all_body_controls"] = timeit(body)
R["E_visible_no_change"] = timeit([hand], change=False)
# is a hide_set mesh still evaluated? move the hand a lot and look at the evaluated mesh with the largest weight change
big = max(vis, key=lambda o: len(o.data.vertices)) if vis else None
for o in vis: o.hide_set(True)
vl.update()
R["B_hide_set_one_control"] = timeit([hand])
if big:
    p = pb[hand]; before = np.array([v.co[:] for v in big.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices])
    if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = (math.cos(0.5), math.sin(0.5), 0, 0)
    else: p.rotation_euler = (1.0, 0, 0)
    vl.update()
    after = np.array([v.co[:] for v in big.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices])
    R["hidden_mesh_still_deformed_max_shift"] = float(np.abs(after - before).max())
    wiggle([hand], 0); vl.update()
for o in vis: o.hide_set(False); o.hide_viewport = True
vl.update()
R["C_hide_viewport_one_control"] = timeit([hand])
for o in vis: o.hide_viewport = False
for o in vis:
    for m in o.modifiers:
        if m.type == 'ARMATURE': m.show_viewport = False
vl.update()
R["D_armature_modifier_off_one_control"] = timeit([hand])
for o in vis:
    for m in o.modifiers:
        if m.type == 'ARMATURE': m.show_viewport = True
vl.update()
R["A2_visible_one_control_again"] = timeit([hand])
print("COST", key, json.dumps(R))
json.dump(dict(key=key, src=src, open=info, verts=nv, drivers=dict(total=nd, invalid=nbad, scripted=nscript, simple=nsimple), cost=R),
          open(os.path.join(P2, "review3", "bodymech", "cost_%s.json" % key), "w"), indent=1, default=str)
