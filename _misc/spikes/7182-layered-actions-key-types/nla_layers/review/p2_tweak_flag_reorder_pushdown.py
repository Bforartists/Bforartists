"""Claims 7 and 8: tweak flag consistency, track reordering, push down from Python."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *


def build():
    reset()
    ob = make_rig()
    ad = ob.animation_data_create()
    out = []
    for i, (n, v) in enumerate((("Base", 0.0), ("L1", 1.0), ("L2", 2.0))):
        a, s = new_action(n, ob, bone_curves("root", "location", [(1, (v, 0, 0)), (40, (v, 0, 0))]))
        out.append(add_track(ad, a, s, n, blend='REPLACE' if i == 0 else 'COMBINE'))
    return ob, ad, out


def op(label, kind, ob, fn, ui_type=None):
    try:
        with ctx(kind, ob, ui_type):
            r = fn()
        print("   RAN  %-50s -> %s" % (label, r))
        return r
    except Exception as e:
        print("   POLL %-50s -> %s" % (label, str(e).strip()[:120]))


print("== 1. RNA enter: scene flag stays False; which NLA editing operators then run on a tweaked AnimData?")
ob, ad, tracks = build()
(tb, sb), (t1, s1), (t2, s2) = tracks
select_strip(ad, t1, s1)
ad.use_tweak_mode = True
print("   use_tweak_mode", ad.use_tweak_mode, "scene.is_nla_tweakmode", bpy.context.scene.is_nla_tweakmode, "ad.action", ad.action.name)
op("nla.tweakmode_enter again (fixes the flag?)", 'NLA_EDITOR', ob, lambda: bpy.ops.nla.tweakmode_enter(use_upper_stack_evaluation=True))
print("   after op: scene.is_nla_tweakmode", bpy.context.scene.is_nla_tweakmode, "ad.use_tweak_mode", ad.use_tweak_mode)
op("nla.tweakmode_exit", 'NLA_EDITOR', ob, lambda: bpy.ops.nla.tweakmode_exit())
print("   after exit op: flag", bpy.context.scene.is_nla_tweakmode, "tweak", ad.use_tweak_mode)

print("   (deleting the tweaked track is tested per case in p3_tweak_delete_crash.py)")

print("== 2. operator enter + RNA exit: stale scene flag; effects")
ob, ad, tracks = build()
(tb, sb), (t1, s1), (t2, s2) = tracks
select_strip(ad, t1, s1)
op("nla.tweakmode_enter", 'NLA_EDITOR', ob, lambda: bpy.ops.nla.tweakmode_enter(use_upper_stack_evaluation=True))
ad.use_tweak_mode = False
print("   flag", bpy.context.scene.is_nla_tweakmode, "tweak", ad.use_tweak_mode)
op("nla.tracks_add", 'NLA_EDITOR', ob, lambda: bpy.ops.nla.tracks_add())
op("anim.channels_move UP", 'NLA_EDITOR', ob, lambda: bpy.ops.anim.channels_move(direction='UP'))
op("nla.tweakmode_enter", 'NLA_EDITOR', ob, lambda: bpy.ops.nla.tweakmode_enter())
fp = os.path.join(HERE, "p2_stale.blend")
bpy.ops.wm.save_as_mainfile(filepath=fp); bpy.ops.wm.open_mainfile(filepath=fp)
print("   after save+reload: scene.is_nla_tweakmode", bpy.context.scene.is_nla_tweakmode, "(stale flag is saved)")
ob = bpy.data.objects["Rig"]; ad = ob.animation_data
op("nla.tweakmode_exit clears it", 'NLA_EDITOR', ob, lambda: bpy.ops.nla.tweakmode_exit())
print("   flag", bpy.context.scene.is_nla_tweakmode)

print("== 3. track reordering with anim.channels_move in an NLA area")
ob, ad, tracks = build()
(tb, sb), (t1, s1), (t2, s2) = tracks
for t in ad.nla_tracks:
    t.select = (t.name == "L1")
print("   before", [t.name for t in ad.nla_tracks], "L1 animated influence", s1.use_animated_influence)
s1.use_animated_influence = True
op("anim.channels_move(direction='UP')", 'NLA_EDITOR', ob, lambda: bpy.ops.anim.channels_move(direction='UP'))
print("   after UP", [t.name for t in ad.nla_tracks], "| L1 strip keeps animated influence F-curve:", ad.nla_tracks["L1"].strips[0].use_animated_influence, len(ad.nla_tracks["L1"].strips[0].fcurves))
op("anim.channels_move(direction='BOTTOM')", 'NLA_EDITOR', ob, lambda: bpy.ops.anim.channels_move(direction='BOTTOM'))
print("   after BOTTOM", [t.name for t in ad.nla_tracks])
for t in ad.nla_tracks:
    t.select = (t.name == "Base")
op("anim.channels_move(direction='TOP') on Base", 'NLA_EDITOR', ob, lambda: bpy.ops.anim.channels_move(direction='TOP'))
print("   after TOP", [t.name for t in ad.nla_tracks])
print("   NlaTracks RNA functions:", [f.identifier for f in bpy.types.NlaTracks.bl_rna.functions])

print("== 4. push down from Python")
ob, ad, tracks = build()
a, s = new_action("Active", ob, bone_curves("root", "location", [(1, (5, 0, 0)), (40, (5, 0, 0))]))
ad.action = a; ad.action_slot = s; ad.action_blend_type = 'COMBINE'; ad.action_influence = 0.5
for i in range(0, 8):
    with ctx('NLA_EDITOR', ob):
        try:
            r = bpy.ops.nla.action_pushdown(track_index=i)
        except Exception as e:
            r = str(e).strip().splitlines()[0][:90]
    if r == {'FINISHED'}:
        print("   RAN nla.action_pushdown(track_index=%d) -> FINISHED" % i)
        break
    print("   nla.action_pushdown(track_index=%d) -> %s" % (i, r))
print("   tracks", [(t.name, t.strips[0].action.name, t.strips[0].blend_type, round(t.strips[0].influence, 2), t.strips[0].use_animated_influence, t.strips[0].extrapolation) for t in ad.nla_tracks], "ad.action", ad.action)
ob, ad, tracks = build()
a, s = new_action("Active", ob, bone_curves("root", "location", [(1, (5, 0, 0)), (40, (5, 0, 0))]))
ad.action = a; ad.action_slot = s
for ui in ('ACTION', 'DOPESHEET'):
    r = op("action.push_down in Dope Sheet ui_type=%s" % ui, 'DOPESHEET_EDITOR', ob, lambda: bpy.ops.action.push_down(), ui)
    if r == {'FINISHED'}:
        break
print("   tracks", [t.name for t in ad.nla_tracks], "ad.action", ad.action)
