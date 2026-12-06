import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
reset()
sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = 50
rig = new_armature("Rig", 2); rig.animation_data_create(); ad = rig.animation_data
P = lambda b, a: 'pose.bones["%s"].%s' % (b, a)
# --- bone custom property + bone location Combine (Q1 bone properties)
rig.pose.bones["b0"]["x"] = 0.0
a1, s1 = make_action("bonebase", rig, {(P("b0","location"), 0): 1.0, ('pose.bones["b0"]["x"]', 0): 2.0})
a2, s2 = make_action("bonelayer", rig, {(P("b0","location"), 0): 0.5, ('pose.bones["b0"]["x"]', 0): 3.0})
# custom-property fcurves use index 0 for scalars
add_strip(ad, a1, s1); add_strip(ad, a2, s2, blend='COMBINE')
ev(10); print("bone loc.x base 1 + layer 0.5 combine ->", rig.pose.bones["b0"].location[0], "| bone custom prop base 2 + 3 combine ->", rig.pose.bones["b0"]["x"], "(0 default => add)")
for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)

win = bpy.context.window_manager.windows[0]; area = win.screen.areas[0]; area.type = 'NLA_EDITOR'
region = [r for r in area.regions if r.type == 'WINDOW'][0]
def ctx(**kw): return bpy.context.temp_override(window=win, area=area, region=region, active_object=rig, object=rig, selected_objects=[rig], selected_editable_objects=[rig], **kw)

# active action for push down
act, slot = make_action("walk", rig, {(P("b0","location"), i): [(1,0.0),(50,1.0)][0:2] for i in range(3)})
ad.action = act; ad.action_slot = slot
def run(label, fn):
    try:
        r = fn(); print("PASS", label, "->", r)
    except Exception as e:
        print("REFUSED", label, "|", repr(str(e)).strip()[:300])
with ctx():
    run("nla.action_pushdown", lambda: bpy.ops.nla.action_pushdown())
print("   tracks:", [(t.name, t.strips[0].action.name, t.strips[0].action_slot and t.strips[0].action_slot.identifier, t.strips[0].blend_type) for t in ad.nla_tracks], "| ad.action", ad.action)
la, ls = make_action("layer", rig, {(P("b0","location"), i): 0.0 for i in range(3)})
tr = ad.nla_tracks.new(); tr.name = "Layer"; st = tr.strips.new("Layer", 1, la); st.blend_type = 'COMBINE'
tr2 = ad.nla_tracks.new(); tr2.name = "Layer2"; st2 = tr2.strips.new("Layer2", 1, make_action("layer2", rig, {(P("b0","location"), i): 0.0 for i in range(3)})[0]); st2.blend_type = 'COMBINE'
def sel(strip):
    for t in ad.nla_tracks:
        t.select = False
        for s in t.strips: s.select = False
    strip.select = True
sel(st)
with ctx():
    run("nla.move_up (strip Layer to track above)", lambda: bpy.ops.nla.move_up())
print("   after move_up tracks:", [(t.name, [s.name for s in t.strips]) for t in ad.nla_tracks])
with ctx():
    run("nla.tracks_add (above_selected)", lambda: bpy.ops.nla.tracks_add(above_selected=True))
print("   tracks:", [t.name for t in ad.nla_tracks])
sel(st2)
with ctx():
    run("nla.mute_toggle", lambda: bpy.ops.nla.mute_toggle())
print("   mute states:", [(t.name, [s.mute for s in t.strips]) for t in ad.nla_tracks])
for t in ad.nla_tracks: t.select = False
ad.nla_tracks[1].select = True
with ctx():
    run("nla.tracks_delete", lambda: bpy.ops.nla.tracks_delete())
with ctx():
    run("nla.bake (visual stack -> new action)", lambda: bpy.ops.nla.bake(frame_start=1, frame_end=50, only_selected=False, bake_types={'POSE'}))
print("   ad.action after nla.bake:", ad.action and ad.action.name, "| tracks kept:", [t.name for t in ad.nla_tracks])
# operators without any context override
try:
    bpy.ops.nla.action_pushdown(); print("PASS pushdown without override")
except Exception as e:
    print("REFUSED nla.action_pushdown without override:", repr(str(e))[:200])
try:
    bpy.ops.nla.tweakmode_enter(); print("PASS tweakmode_enter without override")
except Exception as e:
    print("REFUSED nla.tweakmode_enter without override:", repr(str(e))[:200])
try:
    bpy.ops.nla.bake(frame_start=1, frame_end=5, only_selected=False, bake_types={'POSE'}); print("PASS nla.bake without override")
except Exception as e:
    print("REFUSED nla.bake without override:", repr(str(e))[:200])
