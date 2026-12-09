"""Library override: linked character, local NLA layer tracks, keying into a layer, save/reload."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *

LIB = os.path.join(HERE, "p5_lib.blend")
MAIN = os.path.join(HERE, "p5_shot.blend")
stage = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "all"

if stage in ("all", "lib"):
    reset()
    ob = make_rig("Hero")
    coll = bpy.data.collections.new("HeroColl")
    bpy.context.scene.collection.children.link(coll)
    coll.objects.link(ob); bpy.context.scene.collection.objects.unlink(ob)
    # library rig carries one NLA track of its own (e.g. a rest/idle strip) to see ordering vs local tracks
    a, s = new_action("LibIdle", ob, bone_curves("root", "location", [(1, (0, 0, 0.1)), (40, (0, 0, 0.1))]))
    ad = ob.animation_data_create()
    add_track(ad, a, s, "LibIdle", blend='REPLACE')
    bpy.ops.wm.save_as_mainfile(filepath=LIB)
    print("library written")

if stage in ("all", "shot"):
    reset()
    with bpy.data.libraries.load(LIB, link=True) as (src, dst):
        dst.collections = ["HeroColl"]
    lc = dst.collections[0]
    bpy.context.scene.collection.children.link(lc)
    ov = lc.override_hierarchy_create(bpy.context.scene, bpy.context.view_layer, do_fully_editable=True)
    ob = [o for o in ov.objects if o.type == 'ARMATURE'][0]
    print("override:", ob.name, "is override:", ob.override_library is not None, "editable:", ob.is_editable, "linked tracks:", [t.name for t in ob.animation_data.nla_tracks])
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    ad = ob.animation_data
    # local base action as active action, then push it down with the operator (liboverride aware)
    base, bs = new_action("ShotBase", ob, bone_curves("arm", "rotation_euler", [(1, (0, 0, 0)), (40, (0.5, 0, 0))]))
    ad.action = base; ad.action_slot = bs; ad.action_blend_type = 'REPLACE'
    with ctx('NLA_EDITOR', ob):
        for i in range(0, 6):
            try:
                if bpy.ops.nla.action_pushdown(track_index=i) == {'FINISHED'}:
                    print("   pushdown(track_index=%d) FINISHED" % i); break
            except Exception as e:
                pass
    print("   tracks after pushdown:", [(t.name, t.is_override_data if hasattr(t, 'is_override_data') else '?') for t in ad.nla_tracks])
    # data-API layer track on the override
    try:
        lay, ls = new_action("ShotLayer", ob, bone_curves("arm", "rotation_euler", [(1, (0, 0, 0)), (40, (0, 0, 0))]))
        tr, st = add_track(ad, lay, ls, "Layer", blend='COMBINE')
        print("PASS nla_tracks.new + strips.new on the override ->", [t.name for t in ad.nla_tracks])
    except Exception as e:
        print("REFUSED data-API layer on override:", str(e)[:200]); raise SystemExit
    # try to move the local layer below the linked track
    for t in ad.nla_tracks:
        t.select = (t.name == "Layer")
    with ctx('NLA_EDITOR', ob):
        bpy.ops.anim.channels_move(direction='BOTTOM')
    print("   after channels_move BOTTOM on Layer:", [t.name for t in ad.nla_tracks], "(linked tracks must stay first)")
    with ctx('NLA_EDITOR', ob):
        bpy.ops.anim.channels_move(direction='TOP')
    print("   after channels_move TOP on Layer:", [t.name for t in ad.nla_tracks])
    for how in ('op', 'rna'):
        select_strip(ad, tr, st)
        if how == 'op':
            with ctx('NLA_EDITOR', ob):
                bpy.ops.nla.tweakmode_enter(use_upper_stack_evaluation=True)
        else:
            ad.use_tweak_mode = True
        pb = ob.pose.bones["arm"]
        want = (0.3, -0.6, 0.2) if how == 'op' else (0.1, 0.4, -0.3)
        f = 13 if how == 'op' else 29
        pb.rotation_euler = want
        k = pb.keyframe_insert("rotation_euler", frame=f)
        if how == 'op':
            with ctx('NLA_EDITOR', ob):
                bpy.ops.nla.tweakmode_exit()
        else:
            ad.use_tweak_mode = False
        ev(f)
        show("tweak via %s on override, keyed=%s, final == wanted at %d" % (how, k, f), rot_err_deg(tuple(pb.rotation_euler), want) < 0.06,
             "| got %s" % [round(x, 3) for x in pb.rotation_euler])
    # leave the file in tweak mode to test the override reload path
    select_strip(ad, tr, st)
    with ctx('NLA_EDITOR', ob):
        bpy.ops.nla.tweakmode_enter(use_upper_stack_evaluation=True)
    ev(13); m = mats(ob)
    bpy.ops.wm.save_as_mainfile(filepath=MAIN)
    print("shot written in tweak mode")

if stage in ("all", "reload"):
    bpy.ops.wm.open_mainfile(filepath=MAIN)
    ob = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.override_library][0]
    ad = ob.animation_data
    print("   strips:", [(t.name, [(x.name, x.action.name, x.blend_type) for x in t.strips]) for t in ad.nla_tracks], "blend", ad.action_blend_type)
    print("reloaded override:", ob.name, "tracks:", [t.name for t in ad.nla_tracks], "tweak:", ad.use_tweak_mode,
          "scene flag:", bpy.context.scene.is_nla_tweakmode, "action:", ad.action and ad.action.name)
    ev(13)
    print("   arm rot at 13 after reload:", [round(x, 3) for x in ob.pose.bones["arm"].rotation_euler], "(want 0.3,-0.6,0.2)")
    with ctx('NLA_EDITOR', ob):
        print("   exit op:", bpy.ops.nla.tweakmode_exit())
    ev(13)
    print("   after exit:", [round(x, 3) for x in ob.pose.bones["arm"].rotation_euler])
    print("   override properties stored:", len(ob.override_library.properties))
