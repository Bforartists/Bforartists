"""Review probe: evaluate the same pose of a rig and dump deform bone matrices, to compare builds / load routes.
args: <path> <route: open|lib> <run json name> <out json>"""
import bpy, sys, json, os, math, random
import numpy as np
from mathutils import Euler, Vector
a = sys.argv[sys.argv.index("--") + 1:]
path, route, runj, out = a
CODE = r"D:\bfa_spikes_work\7175-settings\review\code\p2\results"
run = json.load(open(os.path.join(CODE, runj)))
res = dict(build=bpy.app.binary_path, route=route)
if route == "open":
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
else:
    with bpy.data.libraries.load(path, link=False) as (src, dst): dst.objects = list(src.objects)
    for o in bpy.data.objects:
        if not o.users_collection: bpy.context.scene.collection.objects.link(o)
arms = sorted([o for o in bpy.data.objects if o.type == 'ARMATURE'], key=lambda o: (-sum(b.use_deform for b in o.data.bones), -len(o.data.bones)))
rig = arms[0]; pb = rig.pose.bones; vl = bpy.context.view_layer
res["armature"] = rig.name; res["ik_solver"] = rig.pose.ik_solver
res["ik_active"] = [(p.name, c.name, round(c.influence, 3)) for p in pb for c in p.constraints if c.type in ('IK', 'SPLINE_IK') and not c.mute and c.influence > 0]
for s in run.get("switch_info", {}).values():
    if s.get("fk_value") is not None and "error" not in s:
        try: pb[s["bone"]][s["prop"]] = s["fk_value"]
        except Exception as e: res.setdefault("switch_err", []).append(repr(e))
vl.update()
res["ik_active_after_switch"] = [(p.name, c.name, round(c.influence, 3)) for p in pb for c in p.constraints if c.type in ('IK', 'SPLINE_IK') and not c.mute and c.influence > 0]
rnd = random.Random(7)
ctrls = sorted({c for c in run["final"]["ctrl"].values() if c})
for c in ctrls:
    p = pb[c]; e = Euler((rnd.uniform(-.35, .35), rnd.uniform(-.35, .35), rnd.uniform(-.35, .35)))
    if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = e.to_quaternion()
    elif p.rotation_mode == 'AXIS_ANGLE': ax, ang = e.to_quaternion().to_axis_angle(); p.rotation_axis_angle = (ang, *ax)
    else: p.rotation_euler = e.to_quaternion().to_euler(p.rotation_mode)
t = run["final"].get("translate")
if t and t in pb: pb[t].location = Vector((0.02, -0.03, -0.05))
vl.update()
dump = {}
for j, (b, end) in run["final"]["bone"].items():
    m = np.array(rig.matrix_world) @ np.array(pb[b].matrix)
    dump[j] = dict(bone=b, head=(m[:3, 3]).tolist(), tail=(np.array(rig.matrix_world) @ np.append(np.array(pb[b].tail), 1))[:3].tolist(), R=(m[:3, :3]).tolist())
res["dump"] = dump; res["parents"] = {b: (rig.data.bones[b].parent.name if rig.data.bones[b].parent else None) for b, _ in run["final"]["bone"].values()}
json.dump(res, open(out, "w"), indent=1); print("ok", rig.name, len(dump))
