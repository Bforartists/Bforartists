"""How far can the generated rig be lightened by hand without losing behaviour?
 step 1: Child Of (influence 1, no driver) -> plain parent link
 step 2: drop the 84 drivers that only scale control shapes
 step 3: Foot_IK_<side>: Copy Location from the shin (Leg_IK) -> child of Leg_IK with rotation and scale not inherited
Checks deform bones against the unchanged rig in IK/FK poses incl. foot roll, master moved, toe and pole.
usage: lighten.py <steps e.g. 123> <out.blend> <out.json>"""
import bpy, json, math, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv import *
from mathutils import Euler, Vector

A = args(); steps, oblend, ojson = A[0], A[1], A[2]
rig = rig_obj(); pb = rig.pose.bones; DEF = deform(rig)
BIP = "Ctrl_Hand_IK_Left" in pb
CFG = json.load(open("<work>/engines/mixamo/configs/" + ("mixamo__biped_light.json" if BIP else "mixamo__leg_isolated.json")))
SIDES = [s for s in ("Left", "Right") if "Ctrl_Foot_IK_" + s in pb]


def pose(vi, extra):
    zero(rig)
    for n in [x for x in SW if x in pb]:
        pb[n]["ik_fk_switch"] = 0.0 if vi == 0 else 1.0
    for c in CFG["variants"][vi]["controls"]:
        p = pb[c["bone"]]; ax = "XYZ".index(c["axis"])
        if c["channel"] == "location":
            l = p.location.copy(); l[ax] += c["amount"]; p.location = l
        else:
            e = p.rotation_euler.copy(); e[ax] += math.radians(c["amount"]); p.rotation_euler = e
    if extra:
        pb["Ctrl_Master"].location = (0.2, -0.1, 0.05); pb["Ctrl_Master"].rotation_euler = Euler((0.1, 0.2, 0.6))
        for s in SIDES:
            pb["Ctrl_FootRoll_Cursor_" + s].location = (0.0, 0.0, 0.04)     # roll
            pb["Ctrl_Foot_IK_" + s].rotation_euler = Euler((0.2, 0.3, -0.4))
            pb["Ctrl_Foot_IK_" + s].scale = (1.1, 1.1, 1.1)
    rig.update_tag(); upd()
    return snap(rig, DEF)


states = [(0, False), (0, True), (1, True)]
before = [pose(*s) for s in states]
R = {"steps": steps, "changes": []}
drv_paths = {fc.data_path for fc in rig.animation_data.drivers}
if "1" in steps:
    conv = [(p.name, c.subtarget) for p in pb for c in p.constraints if c.type == "CHILD_OF" and c.target == rig and abs(c.influence - 1) < 1e-6]
    activate(rig, "EDIT")
    for n, t in conv:
        eb = rig.data.edit_bones[n]; eb.use_connect = False; eb.parent = rig.data.edit_bones[t]
    bpy.ops.object.mode_set(mode="OBJECT")
    for n, t in conv:
        for c in [c for c in pb[n].constraints if c.type == "CHILD_OF"]:
            pb[n].constraints.remove(c)
    R["changes"].append({"childof_to_parent": conv})
if "2" in steps:
    k = 0
    for fc in list(rig.animation_data.drivers):
        if ".custom_shape_scale" in fc.data_path:
            rig.animation_data.drivers.remove(fc); k += 1
    R["changes"].append({"shape_drivers_removed": k})
if "3" in steps:
    info = []
    for s in SIDES:
        f, leg = "Foot_IK_" + s, "Leg_IK_" + s
        cl = pb[f].constraints.get("Copy Location")
        info.append({"bone": f, "head_tail": cl.head_tail, "foot_head_vs_shin_tail_mm": round((rig.data.bones[f].head_local - rig.data.bones[leg].tail_local).length * 1000, 4)})
        activate(rig, "EDIT"); eb = rig.data.edit_bones
        eb[f].use_connect = False; eb[f].parent = eb[leg]; eb[f].use_inherit_rotation = False; eb[f].inherit_scale = "NONE"
        bpy.ops.object.mode_set(mode="OBJECT")
        pb[f].constraints.remove(pb[f].constraints["Copy Location"])
    R["changes"].append({"copyloc_to_parent": info})
after = [pose(*s) for s in states]
R["deform_change_per_state"] = [mdiff(a, b) for a, b in zip(before, after)]
R["states"] = ["IK config", "IK config + master moved/turned + foot roll + foot turned and scaled 1.1", "FK config + same extras"]
R["bones"] = len(rig.data.bones); R["constraints"] = sum(len(p.constraints) for p in pb); R["drivers"] = len(rig.animation_data.drivers)
zero(rig); upd()
bpy.ops.wm.save_as_mainfile(filepath=oblend, copy=True)
dump(R, ojson); print("LIGHTEN", json.dumps(R))
