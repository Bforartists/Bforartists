"""Reviewer's own helpers (independent of the tester's mxlib)."""
import bpy, math, json, re, sys, os, time
from mathutils import Vector, Matrix, Quaternion

SW = ["Ctrl_Hand_IK_Left", "Ctrl_Hand_IK_Right", "Ctrl_Foot_IK_Left", "Ctrl_Foot_IK_Right"]


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def enable_addon():
    import addon_utils
    addon_utils.enable("bl_ext.user_default.mixamo_rig", default_set=True, persistent=False)
    return hasattr(bpy.ops, "mr") and hasattr(bpy.types.Scene, "mix_source_armature")


def rig_obj():
    return [o for o in bpy.data.objects if o.type == "ARMATURE" and o.name.startswith("MX RIG")][0]


def activate(o, mode="OBJECT"):
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for x in bpy.context.view_layer.objects:
        x.select_set(False)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    if mode != "OBJECT":
        bpy.ops.object.mode_set(mode=mode)


def upd():
    bpy.context.view_layer.update()


def deform(rig):
    return [b.name for b in rig.data.bones if b.use_deform]


def snap(rig, names):
    upd()
    return {n: (rig.matrix_world @ rig.pose.bones[n].matrix).copy() for n in names}


def mdiff(A, B):
    t = r = 0.0
    for n in A:
        if n not in B:
            continue
        t = max(t, (A[n].translation - B[n].translation).length * 1000)
        q = A[n].to_quaternion().rotation_difference(B[n].to_quaternion())
        a = math.degrees(q.angle)
        r = max(r, min(a, 360 - a))
    return round(t, 4), round(r, 4)


def mdiff_bones(A, B):
    return {n: round((A[n].translation - B[n].translation).length * 1000, 3) for n in A if n in B}


def rdiff_bones(A, B):
    out = {}
    for n in A:
        if n in B:
            a = math.degrees(A[n].to_quaternion().rotation_difference(B[n].to_quaternion()).angle)
            out[n] = round(min(a, 360 - a), 3)
    return out


def zero(rig):
    for p in rig.pose.bones:
        p.location = (0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.scale = (1, 1, 1)


def fcurves(act):
    out = []
    try:
        for layer in act.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    out += list(cb.fcurves)
        return out
    except Exception:
        return list(getattr(act, "fcurves", []))


def assign(rig, act):
    ad = rig.animation_data or rig.animation_data_create()
    ad.action = act
    try:
        if ad.action_slot is None and act.slots:
            ad.action_slot = act.slots[0]
    except Exception:
        pass
    return ad.action == act


def dump(o, path):
    json.dump(o, open(path, "w"), indent=1, default=str)
