"""Replace every Child Of constraint (same armature, influence 1, no driver) by a plain parent link, check the posed
deform bones are unchanged (IK config pose + master moved and turned), save for the depth count.
usage: childof_to_parent.py <out.blend> <out.json>"""
import bpy, json, math, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv import *
from mathutils import Euler

A = args(); oblend, ojson = A[0], A[1]; NOSHAPE = "--noshape" in A
rig = rig_obj(); pb = rig.pose.bones; DEF = deform(rig)
CFG = json.load(open("<work>/engines/mixamo/configs/" +
                     ("mixamo__biped_light.json" if "Ctrl_Hand_IK_Left" in pb else "mixamo__leg_isolated.json")))


def pose(vi, master):
    zero(rig)
    for n in [x for x in SW if x in pb]:
        pb[n]["ik_fk_switch"] = 0.0 if vi == 0 else 1.0
    for c in CFG["variants"][vi]["controls"]:
        p = pb[c["bone"]]; ax = "XYZ".index(c["axis"])
        if c["channel"] == "location":
            l = p.location.copy(); l[ax] += c["amount"]; p.location = l
        else:
            e = p.rotation_euler.copy(); e[ax] += math.radians(c["amount"]); p.rotation_euler = e
    if master:
        pb["Ctrl_Master"].location = (0.2, -0.1, 0.05); pb["Ctrl_Master"].rotation_euler = Euler((0.1, 0.2, 0.6))
        if "Ctrl_Hips" in pb: pb["Ctrl_Hips"].location = (0.03, 0.02, -0.04)
    rig.update_tag(); upd()
    return snap(rig, DEF)


states = [(0, False), (0, True), (1, True)]
before = [pose(*s) for s in states]
drv_paths = {fc.data_path for fc in rig.animation_data.drivers}
conv = []
for p in pb:
    for c in list(p.constraints):
        if c.type == "CHILD_OF" and c.target == rig and c.subtarget and abs(c.influence - 1) < 1e-6 \
                and not any(c.name in d and p.name in d for d in drv_paths):
            conv.append((p.name, c.subtarget))
activate(rig, "EDIT")
for n, t in conv:
    eb = rig.data.edit_bones[n]; eb.use_connect = False; eb.parent = rig.data.edit_bones[t]
bpy.ops.object.mode_set(mode="OBJECT")
for n, t in conv:
    for c in list(pb[n].constraints):
        if c.type == "CHILD_OF":
            pb[n].constraints.remove(c)
if NOSHAPE:   # also drop the drivers that only scale control shapes (hide the inactive chain's controls)
    for fc in list(rig.animation_data.drivers):
        if ".custom_shape_scale" in fc.data_path:
            rig.animation_data.drivers.remove(fc)
after = [pose(*s) for s in states]
R = {"converted": conv, "shape_drivers_removed": NOSHAPE, "drivers_left": len(rig.animation_data.drivers), "deform_change_per_state": [mdiff(a, b) for a, b in zip(before, after)],
     "states": ["IK config", "IK config + master and hips moved", "FK config + master and hips moved"]}
zero(rig); upd()
bpy.ops.wm.save_as_mainfile(filepath=oblend, copy=True)
dump(R, ojson); print("C2P", json.dumps(R))
