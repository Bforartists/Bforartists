"""Lightest rig the engine can make through its own inputs: operator options and the skeleton it is given.
Strips biped_light to its 25-bone skeleton, removes bones per variant, presses Create Control Rig, saves.
usage: lightest.py <variant> <out.blend> <out.json>
variants: default, fk_flags (ik_arms/ik_legs off), no_toes, no_arms, legs_only, left_leg_only, no_head"""
import bpy, json, sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv import *

A = args(); var, oblend, ojson = A[0], A[1], A[2]
R = {"variant": var, "addon": enable_addon()}
rig = rig_obj(); pb = rig.pose.bones
eng = {b.name for b in rig.data.bones if any(c.name in ("CTRL", "MCH") for c in b.collections)}
activate(rig)
if rig.animation_data:
    for fc in list(rig.animation_data.drivers):
        rig.animation_data.drivers.remove(fc)
for p in pb:
    while p.constraints:
        p.constraints.remove(p.constraints[0])
shapes = {p.custom_shape for p in pb if p.custom_shape}
drop = set(eng)
P = "mixamorig:"
if var == "no_toes":
    drop |= {P + s + t for s in ("Left", "Right") for t in ("ToeBase", "Toe_End")}
if var == "no_arms":
    drop |= {P + s + t for s in ("Left", "Right") for t in ("Shoulder", "Arm", "ForeArm", "Hand")}
if var == "no_head":
    drop |= {P + t for t in ("Neck", "Head", "HeadTop_End")}
if var == "left_leg_only":
    keep = {P + "Hips"} | {P + "Left" + t for t in ("UpLeg", "Leg", "Foot", "ToeBase", "Toe_End")}
    drop |= {b.name for b in rig.data.bones if b.name not in keep}
if var == "legs_only":
    keep = {P + "Hips"} | {P + s + t for s in ("Left", "Right") for t in ("UpLeg", "Leg", "Foot", "ToeBase", "Toe_End")}
    drop |= {b.name for b in rig.data.bones if b.name not in keep}
bpy.ops.object.mode_set(mode="EDIT")
for b in list(rig.data.edit_bones):
    if b.name in drop:
        rig.data.edit_bones.remove(b)
bpy.ops.object.mode_set(mode="OBJECT")
if "mr_control_rig" in rig.data.keys():
    del rig.data["mr_control_rig"]
for c in list(rig.data.collections):
    if c.name in ("CTRL", "MCH"):
        rig.data.collections.remove(c)
for o in shapes:
    if o and o.name in bpy.data.objects:
        bpy.data.objects.remove(o)
zero(rig); upd()
R["skeleton_bones"] = len(rig.data.bones)
activate(rig)
kw = dict(bake_anim=False, ik_arms=(var != "fk_flags"), ik_legs=(var != "fk_flags"))
t = time.perf_counter()
try:
    R["press"] = list(bpy.ops.mr.make_rig(**kw))
except Exception as e:
    R["press"] = "EXCEPTION: " + str(e).splitlines()[-1][:300]
R["press_ms"] = round((time.perf_counter() - t) * 1000, 1)
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
rig = rig_obj()
R["bones"] = len(rig.data.bones); R["deform"] = len(deform(rig))
R["constraints"] = sum(len(p.constraints) for p in rig.pose.bones)
R["drivers"] = len(rig.animation_data.drivers) if rig.animation_data else 0
R["control_rig_flag"] = "mr_control_rig" in rig.data.keys()
R["switch_values"] = {n: rig.pose.bones[n]["ik_fk_switch"] for n in SW if n in rig.pose.bones and "ik_fk_switch" in rig.pose.bones[n].keys()}
bpy.ops.wm.save_as_mainfile(filepath=oblend, copy=True)
dump(R, ojson); print("LIGHT", json.dumps(R))
