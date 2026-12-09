# Review: does the NLA evaluate slotted (layered) actions? One action, two slots, two objects, NLA strips only.
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def mk(n):
    o = bpy.data.objects.new(n, None); sc.collection.objects.link(o); return o
a, b = mk("Alice"), mk("Bob")
act = bpy.data.actions.new("Shared")
sa = act.slots.new(id_type='OBJECT', name="Alice")
sb = act.slots.new(id_type='OBJECT', name="Bob")
lay = act.layers.new("L"); strip = lay.strips.new(type='KEYFRAME')
for slot, v in ((sa, 10.0), (sb, -7.0)):
    cb = strip.channelbag(slot, ensure=True)
    fc = cb.fcurves.new("location", index=0)
    fc.keyframe_points.insert(1, 0.0); fc.keyframe_points.insert(11, v)
print("is_action_layered", act.is_action_layered, "layers", len(act.layers))
for o, slot in ((a, sa), (b, sb)):
    ad = o.animation_data_create()
    tr = ad.nla_tracks.new()
    st = tr.strips.new("clip", 1, act)
    print(o.name, "NLA strip auto slot:", st.action_slot and st.action_slot.identifier,
          "suitable:", [s.identifier for s in st.action_suitable_slots])
    st.action_slot = slot
    print(o.name, "active action:", ad.action, "strip slot now:", st.action_slot.identifier)
dg = bpy.context.evaluated_depsgraph_get()
for f in (1, 6, 11):
    sc.frame_set(f)
    print("frame", f, "Alice.x", round(a.matrix_world.translation.x, 3), "Bob.x", round(b.matrix_world.translation.x, 3))
# second strip, same action, offset in time + scaled, on Alice
tr2 = a.animation_data.nla_tracks.new()
st2 = tr2.strips.new("clip2", 20, act); st2.action_slot = sa; st2.blend_type = 'ADD'
sc.frame_set(25)
print("frame 25 (strip2 ADD, local 6): Alice.x", round(a.matrix_world.translation.x, 3), "expected ~5 (hold of strip1 10 replaced? see blend)")
# push down operator path from Python data API: animation_data.action + slot -> NLA via track.strips.new is the data path
sc.frame_set(6)
print("check frame 6 Alice 5.0, Bob -3.5 ->", round(a.matrix_world.translation.x, 3), round(b.matrix_world.translation.x, 3))
