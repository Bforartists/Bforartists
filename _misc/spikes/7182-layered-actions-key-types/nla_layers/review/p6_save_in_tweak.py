"""Save while tweaking a layer on a LOCAL rig, reload: is tweak mode restored? (control for p5)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
fp = os.path.join(HERE, "p6_local_tweak.blend")
if "reload" not in sys.argv:
    reset(); ob = make_rig("Hero"); ad = ob.animation_data_create()
    base, bs = new_action("ShotBase", ob, bone_curves("arm", "rotation_euler", [(1, (0, 0, 0)), (40, (0.5, 0, 0))]))
    lay, ls = new_action("ShotLayer", ob, bone_curves("arm", "rotation_euler", [(1, (0, 0, 0)), (40, (0, 0, 0))]))
    add_track(ad, base, bs, "ShotBase", blend='REPLACE'); tr, st = add_track(ad, lay, ls, "Layer", blend='COMBINE')
    select_strip(ad, tr, st)
    with ctx('NLA_EDITOR', ob):
        bpy.ops.nla.tweakmode_enter(use_upper_stack_evaluation=True)
    pb = ob.pose.bones["arm"]; pb.rotation_euler = (0.3, -0.6, 0.2); pb.keyframe_insert("rotation_euler", frame=13)
    ev(13); print("before save, in tweak:", [round(x, 3) for x in pb.rotation_euler], "tweak", ad.use_tweak_mode)
    bpy.ops.wm.save_as_mainfile(filepath=fp)
else:
    bpy.ops.wm.open_mainfile(filepath=fp)
    ob = bpy.data.objects["Hero"]; ad = ob.animation_data
    ev(13)
    print("reloaded: tweak", ad.use_tweak_mode, "flag", bpy.context.scene.is_nla_tweakmode, "action", ad.action and ad.action.name, "blend", ad.action_blend_type,
          "arm", [round(x, 3) for x in ob.pose.bones["arm"].rotation_euler])
    with ctx('NLA_EDITOR', ob):
        bpy.ops.nla.tweakmode_exit()
    ev(13); print("after exit: arm", [round(x, 3) for x in ob.pose.bones["arm"].rotation_euler], "action", ad.action)
