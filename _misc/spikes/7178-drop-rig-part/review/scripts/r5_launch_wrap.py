"""R5: runs the launcher's Python (launch_user.py) HEADLESS to see what it sets up. Its window-only part (the timer that
frames the view and asks the GPU backend) is unregistered before Blender could run it, so no GPU call can happen.
args: <launch_user.py path> <subject> <with_rig 0|1> <logs dir> <out json>"""
import sys, os, json, runpy
import bpy
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
script, subject, with_rig, logs, out = a
sys.argv = [sys.argv[0], "--", subject, with_rig, logs]
g = runpy.run_path(script, run_name="__main__")
timer_was_registered = bpy.app.timers.is_registered(g["setup"])
if timer_was_registered:
    bpy.app.timers.unregister(g["setup"])
res = dict(subject=subject, with_rig=with_rig, timer_registered=timer_was_registered,
           operator_registered=hasattr(bpy.types, "BFA_RIG_OT_drop_part"), shelf_registered=hasattr(bpy.types, "VIEW3D_AST_bfa_rig_parts"),
           part_objects=[o.name for o in bpy.data.objects if o.get("bfa_part_kind")],
           part_is_asset=[o.asset_data is not None for o in bpy.data.objects if o.get("bfa_part_kind")],
           part_in_scene=[o.name in bpy.context.scene.objects for o in bpy.data.objects if o.get("bfa_part_kind")],
           libraries=[(l.name, os.path.basename(os.path.normpath(l.path))) for l in bpy.context.preferences.filepaths.asset_libraries],
           follow_limb=bool(bpy.context.window_manager.bfa_rig_follow_limb))
bpy.context.view_layer.update()
arms = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE']
res["armatures_in_scene"] = [o.name for o in arms]
for o in arms:
    sb = o.data.bones.get("spine_3")
    if sb is not None and "bfa_rig_socket" in sb:
        body = [b for b in bpy.context.scene.objects if b.type == 'MESH' and b.name.startswith("BIPED")][0]
        res["socket_world_minus_body_local_shoulder_mm"] = ((o.matrix_world @ Vector(sb.head_local)) - (body.matrix_world @ Vector((0.195, 0, 1.415)))).length * 1000
        res["upper_arm_head_to_shoulder_mm"] = ((o.matrix_world @ Vector(o.data.bones["DEF-upper_arm.L"].head_local)) - (body.matrix_world @ Vector((0.195, 0, 1.415)))).length * 1000
log = os.path.join(logs, "launch_user_%s.log" % subject)
res["log_lines"] = open(log).read().splitlines() if os.path.exists(log) else []
json.dump(res, open(out, "w"), indent=1)
print("R5", json.dumps(res))
g["bfa_rig_drop"].unregister()
