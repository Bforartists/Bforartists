"""Spike's layers_api.new_layer: strip fixed to the scene range, extrapolation NOTHING. Key outside the range?"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
import layers_api as L
reset()
ob = make_rig(); ad = ob.animation_data_create()
a, s = new_action("Base", ob, bone_curves("arm", "rotation_euler", [(1, (0, 0, 0)), (100, (0.5, 0, 0))]))
ad.action = a; ad.action_slot = s
tr, st = L.new_layer(ob, "Layer 1")
print("layer strip", st.frame_start, st.frame_end, st.extrapolation, "tweak", ad.use_tweak_mode)
pb = ob.pose.bones["arm"]
for f in (30, 70):
    pb.rotation_euler = (0.2, 0.7, 0.0)
    k = pb.keyframe_insert("rotation_euler", frame=f)
    print("key at frame %d (scene 1..50) -> %s" % (f, k))
ad.use_tweak_mode = False
ev(70); print("frame 70 arm", [round(x, 3) for x in pb.rotation_euler], "strip", st.frame_start, st.frame_end)
