"""Claim 6 on a library override: active action as top layer (Combine, influence 0.6), save + reload."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
fp = os.path.join(HERE, "p5c_shot_active.blend")
if "reload" not in sys.argv:
    bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "p5_shot.blend"))
    ob = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.override_library][0]; ad = ob.animation_data
    ad.action = None
    top, ts = new_action("TopLayer", ob, bone_curves("hand", "location", [(1, (0, 0, 0))]))
    ad.action = top; ad.action_slot = ts; ad.action_blend_type = 'COMBINE'; ad.action_influence = 0.6
    pb = ob.pose.bones["arm"]; pb.rotation_euler = (0.9, 0.1, -0.4); print("keyed", pb.keyframe_insert("rotation_euler", frame=20))
    ev(20); print("before save arm", [round(x, 3) for x in pb.rotation_euler])
    bpy.ops.wm.save_as_mainfile(filepath=fp)
else:
    bpy.ops.wm.open_mainfile(filepath=fp)
    ob = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.override_library][0]; ad = ob.animation_data
    ev(20)
    print("after reload arm", [round(x, 3) for x in ob.pose.bones["arm"].rotation_euler], "action", ad.action.name, "blend", ad.action_blend_type, "infl", round(ad.action_influence, 2),
          "tracks", [t.name for t in ad.nla_tracks])
