import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
sc, arm, pg, sp = launch_like("walk")
win = make_win((0, 0, 1)); fill_all(); settle(win, 0.6)
print("INFO subjects", RT.subject_names, "ksig", list(RT._ksig))
LOG_ = []
bpy.app.handlers.depsgraph_update_post.append(lambda s, d: LOG_.append([(u.id.name, u.id.__class__.__name__) for u in d.updates]))
hips = arm.pose.bones["mixamorig:Hips"]
hips.location.x += 0.1; bpy.context.view_layer.update(); win.pump(0.03)
print("INFO after move: moving", dict(RT.moving), LOG_); LOG_.clear()
k0 = R.keys_sig(arm)
hips.keyframe_insert("location", frame=sc.frame_current); bpy.context.view_layer.update()
print("INFO after insert: moving", dict(RT.moving), "dirty", RT.dirty_flag, LOG_, "sig changed", k0 != R.keys_sig(arm), "stored==new", RT._ksig.get(arm.name) == R.keys_sig(arm))
