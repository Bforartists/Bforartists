import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
kind, tag = args()[0], args()[1]
sc, arm, pg, sp = launch_like(kind)
pg.ghost_follow_edit = False
fill_all()
win = make_win((0, 0, 1))
win.pump(0.8)
act = arm.animation_data.action
fcs = [fc for fc in getattr(act, "fcurves", [])] or [fc for l in act.layers for s_ in l.strips for cb in s_.channelbags for fc in cb.fcurves]
fc = next(fc for fc in fcs if sp.bone in fc.data_path and "location" in fc.data_path)
kp = fc.keyframe_points[len(fc.keyframe_points) // 2]
print("INFO key", kp.co.x, sc.frame_current)
kp.co.y += 0.05; kp.handle_left.y += 0.05; kp.handle_right.y += 0.05
fc.update(); arm.update_tag(); bpy.context.view_layer.update()
win.pump(0.9)
import motion_view.mv_runtime as RR
print("INFO sig equal to live after settle:", float(np.abs(RT._msig[arm.name] - RR.motion_sig(arm.name)).max()) if hasattr(RT, "_msig") else None)
for trial in range(2):
    pb = [pb for pb in arm.pose.bones if not pb.select][trial]
    pb.select = True
    bpy.context.view_layer.update()
    for i in range(8):
        d = drawn(win)
        k = ("subj", arm.name)
        print("INFO", trial, i, len(d.get(arm.name, (0, []))[1]), "moving", dict(RT.moving), "is_moving", RT.is_moving(arm.name), "static", RT.is_static(arm.name),
              "alpha", round(RT.fades.alpha(k), 3), "valid", {n: sum(1 for v in m.valid.values() if v) for n, m in RT.cache.meshes.items()}, "dirty", RT.dirty_flag, "edit", RT.edit, "hover", RT.hover is not None)
        win.pump(0.02)
    win.pump(0.6)
