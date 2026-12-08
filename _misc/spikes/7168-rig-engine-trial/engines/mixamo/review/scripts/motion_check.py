"""What body motion does a harness config produce? Applies each variant at full amount (as the harness does: amounts
in the control's local channel), then reports world-space facts of the listed leg/arm chain.
usage: motion_check.py <config.json> <out.json> <armature> <thigh> <shin> <foot> <toe> [<pole_ctrl>]"""
import bpy, json, math, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv import *
from mathutils import Vector, Quaternion

A = args(); cfg = json.load(open(A[0])); out = A[1]; rig = bpy.data.objects[A[2]]; chain = A[3:7]
pb = rig.pose.bones
base = {p.name: (p.location.copy(), p.rotation_euler.copy(), p.rotation_quaternion.copy()) for p in pb}


def restore():
    for p in pb:
        l, e, q = base[p.name]; p.location = l; p.rotation_euler = e; p.rotation_quaternion = q


def world(n):
    return rig.matrix_world @ pb[n].matrix


def facts():
    upd(); W = {n: world(n) for n in chain}
    r = {}
    for n in chain:
        y = W[n].to_3x3() @ Vector((0, 1, 0)); r[n] = {"head": W[n].translation.copy(), "y": y.normalized()}
    return r


def setv(v):
    for s in v.get("set", []):
        exec("rig." + s["path"] + " = " + repr(s["value"]), {"rig": rig})


res = {}
restore(); setv(cfg["variants"][0]); R0 = facts()
for v in cfg["variants"]:
    restore(); setv(v); R0 = facts()
    ctrl_moves = {}
    for c in v["controls"]:
        p = pb[c["bone"]]; ax = "XYZ".index(c["axis"]); before = world(c["bone"]).copy()
        if c["channel"] == "location":
            l = p.location.copy(); l[ax] += c["amount"]; p.location = l
        else:
            a = math.radians(c["amount"])
            if p.rotation_mode == "QUATERNION":
                vv = [0, 0, 0]; vv[ax] = 1; p.rotation_quaternion = p.rotation_quaternion @ Quaternion(vv, a)
            else:
                e = p.rotation_euler.copy(); e[ax] += a; p.rotation_euler = e
        upd(); after = world(c["bone"])
        if c["channel"] == "location":
            d = after.translation - before.translation
            ctrl_moves[c["bone"] + ".loc" + c["axis"]] = [round(x * 1000, 1) for x in d]
        else:
            q = before.to_quaternion().rotation_difference(after.to_quaternion())
            ax_w = q.axis
            ctrl_moves[c["bone"] + ".rot" + c["axis"]] = {"deg": round(math.degrees(q.angle), 1), "world_axis": [round(x, 2) for x in ax_w]}
    R1 = facts(); ch = {}
    for n in chain:
        a, b = R0[n]["y"], R1[n]["y"]
        # signed pitch about world X (positive = bone axis turned from +Y toward +Z ... reported as forward/back below)
        pa = math.degrees(math.atan2(a.z, a.y)); pb_ = math.degrees(math.atan2(b.z, b.y))
        d = (pb_ - pa + 180) % 360 - 180
        ch[n] = {"head_move_mm": [round(x * 1000, 1) for x in (R1[n]["head"] - R0[n]["head"])],
                 "angle_deg": round(math.degrees(a.angle(b)), 1), "pitch_about_world_X_deg": round(d, 1)}
    # relative joint angles (knee: thigh vs shin; ankle: shin vs foot) in the sagittal plane
    def rel(i, j, R):
        a, b = R[chain[i]]["y"], R[chain[j]]["y"]
        return math.degrees(math.atan2(b.z, b.y) - math.atan2(a.z, a.y))
    joints = {}
    for nm, i, j in (("knee", 0, 1), ("ankle", 1, 2), ("toe", 2, 3)):
        joints[nm] = round(((rel(i, j, R1) - rel(i, j, R0)) + 180) % 360 - 180, 1)
    res[v["name"]] = {"controls": ctrl_moves, "chain": ch, "joint_change_deg_sagittal": joints}
restore(); upd()
dump(res, out)
for k, v in res.items():
    print("MOTION", k, json.dumps(v["joint_change_deg_sagittal"]), json.dumps({n: (c["pitch_about_world_X_deg"], c["head_move_mm"]) for n, c in v["chain"].items()}))
    print("   CTRL", json.dumps(v["controls"]))
