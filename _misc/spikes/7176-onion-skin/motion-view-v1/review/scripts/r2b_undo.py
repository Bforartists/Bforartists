"""R2b: a realistic undo sequence with Motion View on: scrub, key, undo, redo. Is the runtime still working afterwards?
bforartists -b --factory-startup <copy of biped_walk.blend> --python r2b_undo.py"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *
from motion_view.mv_runtime import RT, CfgView

rep = Rep("r2b_undo" + os.environ.get("R2B_TAG", ""))
ARM = "PLAIN ARMATURE A"
MV.register()
pg = bpy.context.window_manager.motion_view
sc = bpy.context.scene
arm = bpy.data.objects[ARM]
for o in sc.objects:
    o.select_set(False)
bpy.context.view_layer.objects.active = arm
arm.select_set(True)
bpy.ops.object.mode_set(mode='POSE')
sc.frame_set(25)
RT.setup(CfgView(pg, RT), sc)
RT.pins = [(ARM, "mixamorig:LeftHand", "TIP")]
pg.enabled = True


def settle(n=300):
    for _ in range(n):
        RT.last_update = 0.0
        R.timer_tick()                       # the real timer entry point (it catches and records errors)
        if not RT.cache.pending() and not RT.dirty_flag:
            break


def check(tag):
    arm = bpy.data.objects[ARM]
    sc = bpy.context.scene
    a = RT.cache.arms.get(ARM)
    err = 0.0
    for f in (19, 25, 31):
        d = direct_bones(sc, arm, f)
        if a is None or f not in a.mats:
            err = None
            break
        err = max(err, float(np.abs(d - a.mats[f]).max()))
    sc.frame_set(25)
    try:
        alive = RT.cache.scene.name
    except ReferenceError:
        alive = "DEAD REFERENCE"
    rep(tag, dict(error_text=(D.ERR["text"] or "")[-160:], cache_scene=alive, cache_vs_direct=err, pending=len(RT.cache.pending()) if alive != "DEAD REFERENCE" else None))
    D.ERR["text"] = None


settle()
check("after the first fill")
bpy.ops.ed.undo_push(message="base")
for f in (26, 28, 30):                       # the animator scrubs
    sc.frame_set(f)
    settle(5)
pb = arm.pose.bones["mixamorig:LeftHand"]
pb.rotation_quaternion[1] += 0.3
pb.keyframe_insert("rotation_quaternion", frame=30)
bpy.ops.ed.undo_push(message="key at 30")
settle()
check("after key at 30")
bpy.ops.ed.undo()
settle()
check("after undo")
bpy.ops.ed.redo()
settle()
check("after redo")
# a second edit after the undo/redo
arm = bpy.data.objects[ARM]; sc = bpy.context.scene
pb = arm.pose.bones["mixamorig:LeftHand"]
pb.rotation_quaternion[2] += 0.3
pb.keyframe_insert("rotation_quaternion", frame=19)
bpy.context.view_layer.update()
RT.dirty_flag = True
settle()
check("after a new key at 19 (post undo/redo)")
rep.save()
