import bpy, sys, os, json, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import measure_frozen as M
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
bpy.ops.wm.fbx_import(filepath="D:/LIBRARY/RIGS/Mixamo/F_Running To Turn.fbx")
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
def snap():
    ad = rig.animation_data; fcs = M._action_fcurves(ad.action)
    bpy.context.view_layer.update(); ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return (hashlib.sha256(json.dumps([[fc.data_path, fc.array_index, [(tuple(k.co), tuple(k.handle_left), tuple(k.handle_right), k.interpolation) for k in fc.keyframe_points]] for fc in fcs], default=repr).encode()).hexdigest()[:8],
            hashlib.sha256(json.dumps([[p.name, tuple(p.location), tuple(p.rotation_quaternion), tuple(p.scale)] for p in rig.pose.bones]).encode()).hexdigest()[:8],
            hashlib.sha256(json.dumps([[round(x, 7) for r in p.matrix for x in r] for p in ev.pose.bones]).encode()).hexdigest()[:8], bpy.context.scene.frame_current)
s0 = snap(); print("NEG base", s0)
fc = M._action_fcurves(rig.animation_data.action)[3]; k = fc.keyframe_points[2]; old = k.co[1]
k.co[1] = old + 1e-6; print("NEG key 1e-6", snap(), snap() != s0); k.co[1] = old; print("NEG restored", snap() == s0)
pb = rig.pose.bones[5]; o = tuple(pb.rotation_quaternion); pb.rotation_quaternion = (o[0], o[1] + 1e-6, o[2], o[3]); print("NEG pose 1e-6", snap() != s0); pb.rotation_quaternion = o; print("NEG restored", snap() == s0)
bpy.context.scene.frame_set(10); print("NEG frame", snap() != s0); bpy.context.scene.frame_set(1); print("NEG restored", snap() == s0)
# does a nudge on an animated channel survive a depsgraph update? (is the animation re-evaluated and the nudge overwritten?)
pb = rig.pose.bones["mixamorig:Spine"]; q0 = tuple(pb.rotation_quaternion)
import mathutils
pb.rotation_quaternion = mathutils.Quaternion((1, 0, 0), 0.05) @ pb.rotation_quaternion
bpy.context.view_layer.update(); ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
print("NEG nudge kept after update: original q", q0, "now", tuple(pb.rotation_quaternion), "evaluated", tuple(ev.pose.bones["mixamorig:Spine"].rotation_quaternion))
pb.rotation_quaternion = q0
