import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
reset()
rig = new_armature("Rig", 1); pb = rig.pose.bones["b0"]; rig.animation_data_create(); ad = rig.animation_data
P = 'pose.bones["b0"].'
print("AnimData props:", [p.identifier for p in bpy.types.AnimData.bl_rna.properties if p.identifier.startswith('action')])
print("action_blend_type enum:", [i.identifier for i in bpy.types.AnimData.bl_rna.properties['action_blend_type'].enum_items])
b, bs = make_action("base", rig, {(P+"location", i): v for i, v in enumerate((1.0, 0.5, 0.0))})
add_strip(ad, b, bs)
print("== A. the ACTIVE ACTION above the NLA as a layer (no tweak mode, plain Python)")
for blend in ('COMBINE', 'ADD'):
    for infl in (1.0, 0.5):
        lay, ls = make_action("lay_"+blend+str(infl), rig, {(P+"location", i): [(1,0.0),(100,0.0)] for i in range(3)})
        ad.action = lay; ad.action_slot = ls
        ad.action_blend_type = blend; ad.action_influence = infl
        ev(50)
        pre = list(pb.location)
        want = (3.0, 2.0, 1.0)
        pb.location = want
        ok = pb.keyframe_insert("location", frame=50)
        ev(50)
        verdict("A active action %s infl=%.1f keyed (%s) final == wanted" % (blend, infl, ok), pb.location, want)
        kv = [round(fc.evaluate(50),3) for fc in lay.layers[0].strips[0].channelbag(ls).fcurves]
        print("      pre-pose", [round(x,3) for x in pre], "key stored in layer action", kv)
ad.action = None

print("== B. tweak layer, upper track is REPLACE infl 1.0, operator with upper-stack evaluation: no solution expected")
l1, s1 = make_action("l1", rig, {(P+"location", i): 0.0 for i in range(3)})
up, us = make_action("up", rig, {(P+"location", i): 9.0 for i in range(3)})
for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)
add_strip(ad, b, bs); t1, st1 = add_strip(ad, l1, s1, blend='COMBINE', name='L1'); add_strip(ad, up, us, blend='REPLACE', name='Up')
win = bpy.context.window_manager.windows[0]; area = win.screen.areas[0]; area.type = 'NLA_EDITOR'
region = [r for r in area.regions if r.type == 'WINDOW'][0]
for t in ad.nla_tracks:
    t.select = False
    for s in t.strips: s.select = False
ad.nla_tracks.active = t1; t1.select = True; st1.select = True
with bpy.context.temp_override(window=win, area=area, region=region, active_object=rig, object=rig):
    bpy.ops.nla.tweakmode_enter(use_upper_stack_evaluation=True)
ev(50); print("   pose in tweak with upper evaluated:", [round(x,3) for x in pb.location], "(9,9,9 since Replace hides everything)")
pb.location = (3.0, 2.0, 1.0)
ok = pb.keyframe_insert("location", frame=50)
print("   keyframe_insert returned", ok)
print("   layer action key evaluated:", [round(fc.evaluate(50),3) for fc in l1.layers[0].strips[0].channelbag(s1).fcurves])
with bpy.context.temp_override(window=win, area=area, region=region, active_object=rig, object=rig):
    bpy.ops.nla.tweakmode_exit()
