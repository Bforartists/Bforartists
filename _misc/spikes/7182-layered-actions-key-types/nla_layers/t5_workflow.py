import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
import layers_api as L
reset()
sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = 50
rig = new_armature("Rig", 3)
rig.animation_data_create(); ad = rig.animation_data
P = lambda b, a: 'pose.bones["%s"].%s' % (b, a)
# base walk: location + quaternion keys on 3 bones, as the ACTIVE action made by keyframe_insert
for f, k in ((1, 0.0), (25, 1.0), (50, 0.0)):
    for b in rig.pose.bones:
        b.location = (k, 0.2 * k, 0)
        b.rotation_quaternion = Quaternion((0, 0, 1), 0.5 * k)
        b.keyframe_insert("location", frame=f); b.keyframe_insert("rotation_quaternion", frame=f)
print("base action:", ad.action.name, "slot:", ad.action_slot.identifier, "range", tuple(ad.action.curve_frame_range))
ev(25); base25 = [list(b.location) for b in rig.pose.bones]
print("base pose at 25:", [[round(x,3) for x in v] for v in base25])

print("== 1. new_layer #1 from plain Python (push down + new action/slot + track + Combine strip + tweak)")
tr1, st1 = attempt("new_layer('Layer 1')", lambda: L.new_layer(rig, "Layer 1"))
print("   tracks:", [(t.name, t.strips[0].blend_type, t.strips[0].frame_start, t.strips[0].frame_end, t.strips[0].extrapolation, t.strips[0].action_slot and t.strips[0].action_slot.identifier) for t in ad.nla_tracks])
print("   in tweak:", ad.use_tweak_mode, "| scene.is_nla_tweakmode:", sc.is_nla_tweakmode, "| ad.action:", ad.action and ad.action.name, "| slot", ad.action_slot and ad.action_slot.identifier)
ev(25); verdict("   pose unchanged by empty layer", [x for b in rig.pose.bones for x in b.location], [x for v in base25 for x in v])

print("== 2. key into layer 1 in tweak mode with Python keyframe_insert (b1 raised +1 in Z at frame 25)")
b1 = rig.pose.bones["b1"]
b1.location = (base25[1][0], base25[1][1], 1.0)
print("   keyframe_insert:", b1.keyframe_insert("location", frame=25))
ev(25); verdict("   pose in tweak mode", b1.location, (base25[1][0], base25[1][1], 1.0))
cb = tr1.strips[0].action.layers[0].strips[0].channelbag(tr1.strips[0].action_slot)
print("   layer action fcurves:", [(fc.data_path, fc.array_index, [(round(k.co[0]),round(k.co[1],3)) for k in fc.keyframe_points]) for fc in cb.fcurves])
print("   strip range after keying:", st1.frame_start, st1.frame_end, "action use_frame_range", st1.action.use_frame_range, "(strip keeps scene range)")

print("== 3. second layer, leaving tweak mode with the Python setter")
tr2, st2 = attempt("new_layer('Layer 2')", lambda: L.new_layer(rig, "Layer 2"))
b0 = rig.pose.bones["b0"]
ev(25); print("   pose b0 in tweak L2:", [round(x,3) for x in b0.location])
b0.location = (5.0, 0.0, 0.0); b0.keyframe_insert("location", frame=25)
ev(25); verdict("   L2 key b0", b0.location, (5.0, 0.0, 0.0))
ad.use_tweak_mode = False; ev(25)
print("   after exit: b0", [round(x,3) for x in b0.location], "b1", [round(x,3) for x in b1.location], "| scene.is_nla_tweakmode (stale?):", sc.is_nla_tweakmode)
verdict("   stack b1 keeps layer-1 result", b1.location, (base25[1][0], base25[1][1], 1.0))
verdict("   stack b0 has layer 2 result", b0.location, (5.0, 0.0, 0.0))

print("== 4. mute / solo / influence / strip mute")
tr1.mute = True; ev(25); verdict("   mute L1: b1.z back to base", [b1.location[2]], [0.0]); tr1.mute = False
tr2.is_solo = True; ev(25); print("   solo L2 (all other tracks, base too, disabled): b0", [round(x,3) for x in b0.location], "b1", [round(x,3) for x in b1.location]); tr2.is_solo = False
ev(25); print("   solo off, flags: L1.is_solo", tr1.is_solo, "L2.is_solo", tr2.is_solo)
set_influence(tr1.strips[0], 0.5); ev(25); verdict("   L1 influence 0.5 -> b1.z 0.5", [b1.location[2]], [0.5])
set_influence(tr1.strips[0], 1.0)
tr1.strips[0].mute = True; ev(25); verdict("   strip mute L1", [b1.location[2]], [0.0]); tr1.strips[0].mute = False

print("== 5. reorder: no track-move operator or RNA; test strip move_up operator and a data rebuild")
print("   NlaTracks funcs:", [f.identifier for f in bpy.types.NlaTracks.bl_rna.functions])
print("   operators in bpy.ops.nla matching move/swap/track:", [n for n in dir(bpy.ops.nla) if any(k in n for k in ("move","swap","track"))])
order_before = [t.name for t in ad.nla_tracks]
res = L.rebuild_order(rig, [ad.nla_tracks[0], ad.nla_tracks[2], ad.nla_tracks[1]])
print("   order before", order_before, "after", [t.name for t in ad.nla_tracks])
tr1, st1 = res[2]; tr2, st2 = res[1]   # L1 now on top
ev(25)
print("   after swap L1/L2 order: b0", [round(x,3) for x in b0.location], "b1", [round(x,3) for x in b1.location], "(Combine add order does not change location result)")

print("== 6. merge down: bake visible stack result into one action (anim_utils.bake_action_objects), then replace tracks")
from bpy_extras import anim_utils
opts = anim_utils.BakeOptions(only_selected=False, do_pose=True, do_object=False, do_visual_keying=False, do_constraint_clear=False,
    do_parents_clear=False, do_clean=False, do_location=True, do_rotation=True, do_scale=True, do_bbone=False, do_custom_props=False)
# expected per-frame result of the full stack
exp = {}
for f in (1, 12, 25, 37, 50):
    ev(f); exp[f] = {b.name: (list(b.location), list(b.rotation_quaternion)) for b in rig.pose.bones}
n_actions_before = len(bpy.data.actions)
t0 = time.perf_counter()
acts = attempt("bake_action_objects", lambda: anim_utils.bake_action_objects([(rig, None)], frames=range(1, 51), bake_options=opts))
print("   bake time %.3f s for 50 frames x 3 bones" % (time.perf_counter() - t0))
baked = acts[0]
print("   baked action:", baked.name, "slots:", [s.identifier for s in baked.slots], "| ad.action now:", ad.action and ad.action.name, "| slot", ad.action_slot and ad.action_slot.identifier, "| blend", ad.action_blend_type)
cb = anim_utils.action_get_channelbag_for_slot(baked, ad.action_slot)
print("   baked fcurves:", len(cb.fcurves), "| key types:", {k.type for fc in cb.fcurves for k in fc.keyframe_points}, "| interpolation:", {k.interpolation for fc in cb.fcurves for k in fc.keyframe_points}, "| keys/fcurve:", len(cb.fcurves[0].keyframe_points))
# NLA still evaluating on top of the baked active action (double apply)?
ev(25); print("   with baked action active AND layers still there: b1.z =", round(b1.location[2],3), "(2x would mean double-applied; baked action is REPLACE on top of NLA)")
# remove all layer tracks and put baked result as the one base strip
for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)
ad.action = None
tr, st = add_strip(ad, baked, baked.slots[0], start=1, blend='REPLACE'); st.extrapolation='HOLD'
bad = []
for f, d in exp.items():
    ev(f)
    for b in rig.pose.bones:
        if not close(b.location, d[b.name][0], 1e-3): bad.append((f, b.name, 'loc'))
        if abs(Quaternion(b.rotation_quaternion).dot(Quaternion(d[b.name][1]))) < 0.9999: bad.append((f, b.name, 'quat'))
print(("PASS" if not bad else "FAIL"), "merged result equals the stack result at frames", list(exp), "mismatches:", bad)
print("   actions in file:", [a.name for a in bpy.data.actions], "(layer actions stay as orphan data with 0 users unless fake user / purged)", [(a.name, a.users) for a in bpy.data.actions])
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(os.path.abspath(__file__)), "t5_workflow.blend"))
