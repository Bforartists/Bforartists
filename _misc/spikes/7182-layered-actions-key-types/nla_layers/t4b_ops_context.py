import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
reset()
wm = bpy.context.window_manager
print("windows in background:", len(wm.windows), "screens:", [s.name for s in bpy.data.screens][:5])
win = wm.windows[0] if wm.windows else None
if win:
    print("areas:", [(a.type) for a in win.screen.areas])
def nla_override():
    win = bpy.context.window_manager.windows[0]
    area = win.screen.areas[0]
    area.type = 'NLA_EDITOR'
    region = [r for r in area.regions if r.type == 'WINDOW'][0]
    return win, area, region
try:
    win, area, region = nla_override()
    print("area switched to", area.type, "region", region.type)
except Exception as e:
    print("FAIL could not make an NLA area:", repr(str(e))); raise SystemExit

# a rig with base + two layers
rig = new_armature("Rig", 1); pb = rig.pose.bones["b0"]; rig.animation_data_create(); ad = rig.animation_data
P = 'pose.bones["b0"].'
b, bs = make_action("base", rig, {(P+"location", i): v for i, v in enumerate((1.0, 0.5, 0.0))})
l1, s1 = make_action("l1", rig, {(P+"location", i): 0.0 for i in range(3)})
l2, s2 = make_action("l2", rig, {(P+"location", i): [(1, 0.0),(100, 0.0)] for i in range(3)})
add_strip(ad, b, bs)
t1, st1 = add_strip(ad, l1, s1, blend='COMBINE', name="L1")
t2, st2 = add_strip(ad, l2, s2, blend='COMBINE', name="L2")
# give layer 2 a constant offset (1,1,1) so it matters
l2b, s2b = make_action("l2b", rig, {(P+"location", i): 1.0 for i in range(3)})
st2.action = l2b; st2.action_slot = s2b
ev(50); print("full stack pose:", [round(x,3) for x in pb.location], "(expected 2,1.5,1)")

def select(tr, st):
    for t in ad.nla_tracks:
        t.select = False
        for s in t.strips: s.select = False
    ad.nla_tracks.active = tr; tr.select = True; st.select = True

for upper in (False, True):
    select(t1, st1)
    try:
        with bpy.context.temp_override(window=win, area=area, region=region, active_object=rig, object=rig, selected_objects=[rig]):
            r = bpy.ops.nla.tweakmode_enter(use_upper_stack_evaluation=upper)
        print("PASS nla.tweakmode_enter(use_upper_stack_evaluation=%s) ->" % upper, r, "| use_tweak_mode", ad.use_tweak_mode)
    except Exception as e:
        print("REFUSED nla.tweakmode_enter(upper=%s):" % upper, repr(str(e))[:300]); continue
    if ad.use_tweak_mode:
        ev(50); print("   pose while tweaking L1 (upper_eval=%s):" % upper, [round(x,3) for x in pb.location])
        want = (5.0, 5.0, 5.0)
        pb.location = want
        ok = pb.keyframe_insert("location", frame=50)
        ev(50)
        print("   keyed ->", ok, "pose in tweak after key:", [round(x,3) for x in pb.location], "key in L1:", [round(fc.evaluate(50),3) for fc in l1.layers[0].strips[0].channelbag(s1).fcurves])
        print("   scene.is_nla_tweakmode before exit:", bpy.context.scene.is_nla_tweakmode)
        with bpy.context.temp_override(window=win, area=area, region=region, active_object=rig, object=rig):
            bpy.ops.nla.tweakmode_exit()
        ev(50)
        verdict("   final stack pose after exit equals wanted (upper_eval=%s)" % upper, pb.location, want)
        # reset key
        for fc in l1.layers[0].strips[0].channelbag(s1).fcurves:
            for kp in list(fc.keyframe_points):
                if kp.co[0] == 50: fc.keyframe_points.remove(kp)

print("== stale flag test: leave tweak with the Python setter, then try the operator again")
select(t1, st1)
with bpy.context.temp_override(window=win, area=area, region=region, active_object=rig, object=rig):
    bpy.ops.nla.tweakmode_enter()
ad.use_tweak_mode = False
print("   after python exit: ad.use_tweak_mode", ad.use_tweak_mode, "scene.is_nla_tweakmode", bpy.context.scene.is_nla_tweakmode)
try:
    with bpy.context.temp_override(window=win, area=area, region=region, active_object=rig, object=rig):
        bpy.ops.nla.tweakmode_enter()
    print("   re-enter by operator OK")
except Exception as e:
    print("REFUSED re-enter by operator after python exit:", repr(str(e))[:200])
print("== can the exit operator clear the stale scene flag?")
try:
    with bpy.context.temp_override(window=win, area=area, region=region, active_object=rig, object=rig):
        r = bpy.ops.nla.tweakmode_exit()
    print("PASS nla.tweakmode_exit ->", r, "| scene.is_nla_tweakmode now", bpy.context.scene.is_nla_tweakmode)
except Exception as e:
    print("REFUSED nla.tweakmode_exit:", repr(str(e))[:200])
print("== python setter does NOT set the upper-stack flag; no RNA property for it:", [p.identifier for p in bpy.types.AnimData.bl_rna.properties if 'upper' in p.identifier.lower() or 'stack' in p.identifier.lower()])
