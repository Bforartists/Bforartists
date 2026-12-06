"""Claim 9: merge down through bake_action_objects; key timing, interpolation, non-transform channels; orphan actions on save."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
from bpy_extras import anim_utils

print("== 0. t5_workflow.blend: are the 0-user layer actions really gone after save + reload?")
bpy.ops.wm.open_mainfile(filepath=os.path.join(os.path.dirname(HERE), "t5_workflow.blend"))
print("   actions in file:", [(a.name, a.users, a.use_fake_user) for a in bpy.data.actions])

reset()
ob = make_rig()
ad = ob.animation_data_create()
con = ob.pose.bones["arm"].constraints.new('COPY_ROTATION'); con.target = ob; con.subtarget = "root"; con.influence = 0.0
base, bs = new_action("Base", ob, {**bone_curves("arm", "rotation_euler", [(1, (0, 0, 0)), (20, (0.6, 0, 0.2)), (40, (0, 0.3, 0))]),
                                   **bone_curves("spine", "rotation_quaternion", [(1, (1, 0, 0, 0)), (40, tuple(Quaternion((0, 0, 1), 0.8)))])})
l1, l1s = new_action("L1", ob, {**bone_curves("arm", "rotation_euler", [(7, (0, 0.4, 0)), (27, (0.2, -0.3, 0))]),
                                ('pose.bones["arm"].constraints["Copy Rotation"].influence', 0): [(1, 0.0), (33, 0.8)]})
l2, l2s = new_action("L2", ob, {**bone_curves("spine", "rotation_quaternion", [(13, tuple(Quaternion((1, 0, 0), 0.5))), (33, (1, 0, 0, 0))])})
add_track(ad, base, bs, "Base", blend='REPLACE')
add_track(ad, l1, l1s, "L1", blend='COMBINE')
add_track(ad, l2, l2s, "L2", blend='COMBINE')

def sample():
    out = {}
    for f in range(1, 41):
        ev(f)
        out[f] = (channels(ob), round(con.influence, 4))
    return out

ref = sample()
keyed = sorted({int(k.co[0]) for a in (base, l1, l2) for cb in a.layers[0].strips[0].channelbags for fc in cb.fcurves for k in fc.keyframe_points})
print("   union of keyed frames:", keyed)
opts = anim_utils.BakeOptions(only_selected=False, do_pose=True, do_object=False, do_visual_keying=False, do_constraint_clear=False,
                              do_parents_clear=False, do_clean=False, do_location=True, do_rotation=True, do_scale=True, do_bbone=False,
                              do_custom_props=False)
print("   ad.action_blend_type before bake:", ad.action_blend_type)
(baked,) = anim_utils.bake_action_objects([(ob, None)], frames=keyed, bake_options=opts)
print("   ad.action_blend_type after bake:", ad.action_blend_type, "(bake forces REPLACE)")
cb = anim_utils.action_get_channelbag_for_slot(baked, ad.action_slot)
print("   baked F-curves:", len(cb.fcurves), "keys per F-curve:", len(cb.fcurves[0].keyframe_points), "interp:", {k.interpolation for fc in cb.fcurves for k in fc.keyframe_points},
      "paths include constraint influence:", any("constraints" in fc.data_path for fc in cb.fcurves))
for t in list(ad.nla_tracks):
    ad.nla_tracks.remove(t)

def compare(label):
    worst = (0, None); keyed_worst = 0
    infl_bad = 0
    for f in range(1, 41):
        ev(f)
        e = max_err(channels(ob), ref[f][0])
        if f in keyed:
            keyed_worst = max(keyed_worst, e)
        if e > worst[0]:
            worst = (e, f)
        if abs(con.influence - ref[f][1]) > 1e-3:
            infl_bad += 1
    print("   %-46s max err at keyed frames %.4f | worst between keys %.4f (frame %s) | constraint influence wrong on %d/40 frames" % (label, keyed_worst, worst[0], worst[1], infl_bad))

compare("bake on keyed frames only, LINEAR")
for fc in cb.fcurves:
    for k in fc.keyframe_points:
        k.interpolation = 'BEZIER'; k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
    fc.update()
compare("same keys switched to BEZIER auto-clamped")
print("   note: do_clean only removes keys whose value equals both neighbours (flat runs); it does not restore the original timing")
