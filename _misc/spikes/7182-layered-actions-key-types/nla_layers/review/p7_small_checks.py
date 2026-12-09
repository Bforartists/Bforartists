import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
print("== quaternion constructor wraps the angle:", [round(x, 4) for x in Quaternion((1, 0, 0), 6.0)], "w for 6.0 rad would be", round(math.cos(3.0), 4))
reset()
ob = bpy.data.objects.new("O", None); bpy.context.scene.collection.objects.link(ob); ad = ob.animation_data_create()
a, s = new_action("A", ob, {("location", 0): [(1, 1.0), (40, 1.0)]})
b, bs = new_action("B", ob, {("location", 0): [(1, 3.0), (40, 3.0)]})
add_track(ad, a, s, "Base", blend='REPLACE')
tr = ad.nla_tracks.new(); st = tr.strips.new("B", 1, b); st.blend_type = 'REPLACE'
print("== claim 2: plain influence")
st.influence = 0.25; print("   set 0.25 -> read back before eval:", st.influence)
ev(10); print("   after frame_set: influence", round(st.influence, 3), "x", round(ob.location[0], 3), "(0.25 would give 1.5)")
st.use_animated_influence = True
print("   animated on: F-curve keys", [(k.co[0], round(k.co[1], 3)) for k in st.fcurves[0].keyframe_points])
st.influence = 0.25; ev(11); ev(10); print("   animated on, set 0.25 again then eval -> influence", round(st.influence, 3), "(F-curve wins; slider edits need a key, as with any animated property)")
print("== claim 4: two-slot action without a matching name evaluates nothing")
c = bpy.data.actions.new("C"); c.slots.new('OBJECT', "X"); c.slots.new('OBJECT', "Y")
for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)
cs = c.layers.new("L").strips.new(type='KEYFRAME')
for sl in c.slots:
    fc = cs.channelbag(sl, ensure=True).fcurves.new("location", index=0); fc.keyframe_points.insert(1, 7.0)
ob.location = (0, 0, 0)
tr = ad.nla_tracks.new(); st = tr.strips.new("C", 1, c)
ev(5); print("   slot", st.action_slot, "x =", ob.location[0], "(7 would mean evaluated)")
print("== push down via Dope Sheet action editor operator")
ad.action = a; ad.action_slot = s
win = bpy.context.window_manager.windows[0]; area = win.screen.areas[0]; area.type = 'DOPESHEET_EDITOR'; area.spaces.active.mode = 'ACTION'
region = [r for r in area.regions if r.type == 'WINDOW'][0]
bpy.context.view_layer.objects.active = ob
try:
    with bpy.context.temp_override(window=win, area=area, region=region, active_object=ob, object=ob):
        print("   action.push_down ->", bpy.ops.action.push_down())
except Exception as e:
    print("   action.push_down refused:", str(e)[:120])
print("   tracks", [t.name for t in ad.nla_tracks], "ad.action", ad.action)
