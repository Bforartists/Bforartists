"""Same keyed animation evaluated with the add-on registered or not, in Object Mode and in Pose Mode (stepping the frames
as playback does). Writes deform matrices for later comparison.  usage: onoff.py <out.json> [on]"""
import bpy, json, math, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv import *

A = args(); out = A[0]; ON = "on" in A[1:]
R = {"addon": enable_addon() if ON else False, "blender": bpy.app.version_string, "hash": bpy.app.build_hash.decode() if isinstance(bpy.app.build_hash, bytes) else bpy.app.build_hash}
CFG = json.load(open("<work>/engines/mixamo/configs/mixamo__biped_light.json"))
rig = rig_obj(); pb = rig.pose.bones; DEF = deform(rig)
FR = (1, 11, 21)
# key in Object Mode (no handler involvement while keying)
activate(rig); zero(rig)
for fr, f in zip(FR, (0.0, 0.5, 1.0)):
    for vi in (0, 1):
        for c in CFG["variants"][vi]["controls"]:
            p = pb[c["bone"]]; ax = "XYZ".index(c["axis"])
            if c["channel"] == "location":
                l = p.location.copy(); l[ax] = c["amount"] * f; p.location = l
            else:
                e = p.rotation_euler.copy(); e[ax] = math.radians(c["amount"]) * f; p.rotation_euler = e
            p.keyframe_insert("location" if c["channel"] == "location" else "rotation_euler", frame=fr, group=p.name)
    for n in SW:
        pb[n]["ik_fk_switch"] = 1.0 if fr == 21 else 0.0
        pb[n].keyframe_insert('["ik_fk_switch"]', frame=fr, group=n)


def walk(mode):
    activate(rig, mode); res = {}
    for fr in range(1, 22):
        bpy.context.scene.frame_set(fr); upd()
        if fr in FR or fr in (20,):
            res[fr] = {n: [list(r) for r in (rig.matrix_world @ pb[n].matrix)] for n in DEF}
    # evaluate frame 21 once more after leaving it (fresh evaluation of the keys)
    bpy.context.scene.frame_set(20); bpy.context.scene.frame_set(21); upd()
    res["21_again"] = {n: [list(r) for r in (rig.matrix_world @ pb[n].matrix)] for n in DEF}
    res["fk_ctrl_unkeyed_after"] = {n: [round(x, 4) for x in pb[n].location] for n in ("Ctrl_Foot_IK_Left", "Ctrl_LegPole_IK_Left", "Ctrl_Hand_IK_Left")}
    return res


R["object_mode"] = walk("OBJECT")
R["pose_mode"] = walk("POSE")
dump(R, out); print("ONOFF done", R["addon"])
