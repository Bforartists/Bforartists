import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
sc, arm, pg, sp = launch_like("walk")
pg.ghost_mode = 'EVERY'
win = make_win((0, 0, 1)); fill_all(); settle(win, 0.6)
print("INFO drawn", drawn(win))
hips = arm.pose.bones["mixamorig:Hips"]
hips.location.x += 0.1; bpy.context.view_layer.update(); win.pump(0.03)
print("INFO kscan has", list(RT._kscan), "edit", RT.edit)
hips.keyframe_insert("location", frame=sc.frame_current); bpy.context.view_layer.update()
print("INFO spans", RT.stale_spans, "dirty", RT.dirty_flag)
print("INFO drawn after", drawn(win))
